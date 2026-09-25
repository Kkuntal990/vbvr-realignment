"""Behavioral safeguards for independent best-of-five review, with no API requests."""

import base64
import copy
import json
import re

import cv2
import numpy as np
import pytest
from PIL import Image

from scripts.natural_omni import selection_review as review
from scripts.natural_omni.client import sha256, write_json


def inventory():
    return {
        "opening_objects": [
            {
                "id": "disk",
                "kind": "disk",
                "appearance": "orange",
                "marking": "none",
                "center_x": 0.2,
                "center_y": 0.5,
                "uncertain": False,
            }
        ],
        "ending_objects": [
            {
                "id": "disk",
                "kind": "disk",
                "appearance": "orange",
                "marking": "none",
                "center_x": 0.8,
                "center_y": 0.5,
                "uncertain": False,
            }
        ],
        "granularity": "one visible disk",
        "complete": True,
        "uncertainties": [],
    }


def contract():
    return {
        "opening": "One disk starts on the left",
        "objects": "One disk",
        "camera": "Fixed",
        "final_state": "Disk ends on the right",
        "inventory": inventory(),
        "constraints": [
            {
                "id": phase,
                "phase": phase,
                "start_s": index * 0.5,
                "end_s": (index + 1) * 0.5,
                "expected": phase + " observed disk position",
                "critical": True,
                "confidence": 1,
                "uncertainty": "",
            }
            for index, phase in enumerate(review.PHASES)
        ],
        "uncertainties": [],
        "sufficient_evidence": True,
    }


def assessment(identifier="C1"):
    return {
        "candidate_id": identifier,
        "inventory_comparison": {
            "outcome": "pass",
            "opening_correspondence": "one disk",
            "ending_correspondence": "one disk",
        },
        "checks": [
            {
                "constraint_id": c["id"],
                "outcome": "pass",
                "source_start_s": c["start_s"],
                "source_end_s": c["end_s"],
                "candidate_start_s": c["start_s"],
                "candidate_end_s": c["end_s"],
                "observation": c["expected"],
            }
            for c in contract()["constraints"]
        ],
        "scores": {name: 4 for name in review.DIMENSIONS},
        "issues": [],
        "critical_evidence_uncertain": False,
        "uncertainties": [],
        "summary": "All three states agree",
    }


def technical():
    return {"issues": [], "decode_passed": True}


def comparison():
    return {
        "ranking": [f"C{i}" for i in range(1, 6)],
        "candidates": [
            {
                "candidate_id": f"C{i}",
                "issues": [],
                "critical_evidence_uncertain": False,
                "reason": "Observed faithful motion",
            }
            for i in range(1, 6)
        ],
        "reason": "Fidelity first",
        "source_contract_corrections": [],
    }


@pytest.mark.parametrize("failure", ["fail", "uncertain"])
def test_correct_final_frame_cannot_override_wrong_or_unknown_intermediate_action(failure):
    result = assessment()
    result["checks"][1]["outcome"] = failure
    decision = review.decision(result, contract(), technical())
    assert not decision["automated_acceptance"]
    assert not decision["quality_certified"]
    assert decision["critical_failures"] or decision["critical_uncertainties"]


def test_source_uncertainty_and_comparison_critical_issue_are_hard_vetoes():
    source = contract()
    source["constraints"][0]["confidence"] = 0.6
    assert not review.decision(assessment(), source, technical())["automated_acceptance"]
    source = contract()
    issue = {
        "severity": "critical",
        "observation": "Extra disk appears",
        "start_s": 1,
        "end_s": 1.5,
    }
    decision = review.decision(assessment(), source, technical(), {"issues": [issue]})
    assert not decision["automated_acceptance"]
    assert "Extra disk appears" in decision["critical_failures"]


def test_full_decode_does_not_make_a_shortened_video_acceptable():
    source = {"stream": {"duration": 5, "fps": 10}, "decode_passed": True}
    candidate = {"stream": {"duration": 4.5, "fps": 24}, "decode_passed": True}
    evidence = review.technical_verdict(source, candidate)
    assert evidence["issues"][0]["severity"] == "critical"
    assert not review.decision(assessment(), contract(), evidence)["automated_acceptance"]


def candidate_set():
    return {
        f"C{i}": {
            "review": assessment(f"C{i}"),
            "technical": technical(),
            "identity": {"seed": i * 101, "video": f"video-{i}.mp4", "video_sha256": str(i) * 64},
        }
        for i in range(1, 6)
    }


def test_all_bad_candidates_still_have_best_available_but_no_accepted_choice():
    candidates = candidate_set()
    for candidate in candidates.values():
        candidate["review"]["checks"][1]["outcome"] = "fail"
    ranked = review.rank_candidates(candidates, comparison(), contract())
    assert len(ranked) == 5
    assert ranked[0]["candidate_id"] == "C1"
    assert not any(c["automated_acceptance"] for c in ranked)


def test_comparative_visual_preference_cannot_resurrect_disqualified_candidate():
    candidates = candidate_set()
    candidates["C1"]["review"]["checks"][0]["outcome"] = "fail"
    ranked = review.rank_candidates(candidates, comparison(), contract())
    assert ranked[0]["candidate_id"] == "C2"
    assert ranked[-1]["candidate_id"] == "C1"
    assert not ranked[-1]["automated_acceptance"]


def test_contradicted_source_contract_prevents_acceptance_of_every_candidate():
    compare = comparison()
    compare["source_contract_corrections"] = ["Source has two disks, not one"]
    ranked = review.rank_candidates(candidate_set(), compare, contract())
    assert not any(c["automated_acceptance"] for c in ranked)


def test_missing_check_duplicate_rank_and_invented_timestamps_are_rejected():
    result = assessment()
    result["checks"].pop()
    with pytest.raises(ValueError, match="every source constraint"):
        review.validate_candidate(result, contract(), "C1", 2, 2)
    result = assessment()
    result["checks"][0]["candidate_end_s"] = 20
    with pytest.raises(ValueError, match="outside supplied clip"):
        review.validate_candidate(result, contract(), "C1", 2, 2)
    compare = comparison()
    compare["ranking"][0] = "C2"
    with pytest.raises(ValueError, match="rank all five"):
        review.validate_comparison(compare, set(candidate_set()), {f"C{i}": 2 for i in range(1, 6)})


def write_video(path, color):
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 4, (96, 64))
    assert writer.isOpened()
    for index in range(8):
        frame = np.full((64, 96, 3), 240, np.uint8)
        cv2.circle(frame, (12 + index * 10, 32), 7, color, -1)
        writer.write(frame)
    writer.release()


@pytest.fixture
def run_root(tmp_path):
    source = tmp_path / "inputs/G-13/00000/padded.mp4"
    write_video(source, (0, 100, 255))
    image_dir = tmp_path / "images/G-13/00000/attempt-01"
    image_dir.mkdir(parents=True)
    reference = image_dir / "reference.png"
    Image.new("RGB", (96, 64), "tan").save(reference)
    write_json(
        tmp_path / "selections/G-13/00000.json",
        {
            "image_attempt": str(image_dir.relative_to(tmp_path)),
            "reference_sha256": sha256(reference),
        },
    )
    for index, seed in enumerate((101, 202, 303, 404, 505)):
        video = tmp_path / f"videos/G-13/00000/seed-{seed}/attempt-01/raw.mp4"
        write_video(video, (index * 30, 100, 255))
        write_json(
            video.parent / "response.json",
            {
                "kind": "video",
                "status": "completed",
                "output_sha256": sha256(video),
            },
        )
    write_json(
        tmp_path / "manifest.json",
        {
            "samples": [
                {
                    "family": "G-13",
                    "sample": "00000",
                    "source_prompt": "Move the disk",
                    "padded_sha256": sha256(source),
                    "stream": {"duration": 2, "fps": 4},
                }
            ],
            "seeds": [101, 202, 303, 404, 505],
            "analysis_model": "test-google-review",
            "reservation_ceiling_usd": 100,
        },
    )
    return tmp_path


def fake_provider(request, dest, kind, *_):
    assert kind == "text"
    properties = request["response_format"]["schema"]["properties"]
    prompt = request["input"][0]["content"][-1]["text"]
    if "opening_objects" in properties:
        value = inventory()
    elif "constraints" in properties:
        value = contract()
    elif "checks" in properties:
        identifier = re.search(r"specialist for candidate (C\d)", prompt)[1]
        value = assessment(identifier)
    else:
        value = comparison()
    write_json(dest / "raw.txt", value)
    write_json(
        dest / "response.json",
        {
            "kind": "text",
            "status": "completed",
            "output_sha256": sha256(dest / "raw.txt"),
        },
    )


def test_dense_evidence_includes_exact_last_frame_and_never_upsamples_native_source(run_root):
    video = run_root / "inputs/G-13/00000/padded.mp4"
    dense = review.dense_evidence(video, video.parent / "test-evidence")
    assert dense["sampled_indices"] == list(range(8))
    assert dense["sampled_fps"] == 4
    assert dense["semantic_full_frame_verification"] is False


def test_end_to_end_blind_reviews_resume_and_pin_exact_candidate_versions(run_root, monkeypatch):
    from scripts.natural_omni.campaign import StateCache, next_attempt

    requests = []

    def generate(request, *args):
        requests.append(copy.deepcopy(request))
        fake_provider(request, *args)

    monkeypatch.setattr(review, "generate", generate)
    review.worker(run_root, "G-13", "00000", "source-contract")
    for seed in (101, 202, 303, 404, 505):
        review.worker(run_root, "G-13", "00000", "inventory", seed)
        review.worker(run_root, "G-13", "00000", "candidate", seed)
    review.worker(run_root, "G-13", "00000", "comparison")
    assert len(requests) == 12
    cache = StateCache(run_root)
    comparison_base = review.review_parent(run_root, "G-13", "00000", "comparison")
    assert cache.done(comparison_base, "comparison") is not None
    selection = review.current_selection(run_root, "G-13", "00000")
    (run_root / "best-of-five/G-13/00000.json").unlink()
    compare_dir = review.latest_review(run_root, "G-13", "00000", "comparison")
    (compare_dir / "selection.json").unlink()
    assert review.current_selection(run_root, "G-13", "00000") is None
    cache.invalidate(comparison_base)
    assert cache.done(comparison_base, "comparison") is None
    assert next_attempt(cache, comparison_base, 5) == (1, None)
    review.worker(run_root, "G-13", "00000", "comparison")
    assert len(requests) == 12
    assert review.current_selection(run_root, "G-13", "00000") == selection
    cache.invalidate(comparison_base)
    assert cache.done(comparison_base, "comparison") == compare_dir
    for request in requests:
        content = request["input"][0]["content"]
        text = " ".join(part.get("text", "") for part in content)
        assert "seed-" not in text and "generation_plan" not in text
        assert all(
            part["processing"] == {"type": "static", "fps": 4}
            for part in content
            if part["type"] == "video"
        )
    final_content = requests[-1]["input"][0]["content"]
    assert len([p for p in final_content if p["type"] == "video"]) == 6
    selection = json.loads((run_root / "best-of-five/G-13/00000.json").read_text())
    assert len(selection["ranking"]) == 5
    assert selection["accepted_best"] is not None
    assert selection["quality_certified"] is False
    assert review.current_selection(run_root, "G-13", "00000") == selection
    review.worker(run_root, "G-13", "00000", "comparison")
    assert len(requests) == 12
    newer = run_root / "videos/G-13/00000/seed-101/attempt-02/raw.mp4"
    write_video(newer, (255, 0, 0))
    write_json(
        newer.parent / "response.json",
        {
            "kind": "video",
            "status": "completed",
            "output_sha256": sha256(newer),
        },
    )
    assert review.latest_review(run_root, "G-13", "00000", "candidate", 101) is None
    assert review.latest_review(run_root, "G-13", "00000", "comparison") is None
    assert review.current_selection(run_root, "G-13", "00000") is None
    candidate_base = review.review_parent(run_root, "G-13", "00000", "candidate", 101)
    cache.invalidate(candidate_base)
    cache.invalidate(comparison_base)
    assert cache.done(candidate_base, "candidate") is None
    assert cache.done(comparison_base, "comparison") is None
    assert next_attempt(cache, candidate_base, 5) == (2, None)
    assert next_attempt(cache, comparison_base, 5) == (2, None)


def test_changed_source_is_rejected_before_provider_call(run_root, monkeypatch):
    monkeypatch.setattr(review, "generate", lambda *args: pytest.fail("Unexpected provider call"))
    (run_root / "inputs/G-13/00000/padded.mp4").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed pinned"):
        review.worker(run_root, "G-13", "00000", "source-contract")


def test_geometry_veto_repairs_published_selection_without_changing_provider_history(
    run_root, monkeypatch
):
    requests = []

    def provider(request, *args):
        requests.append(request)
        fake_provider(request, *args)

    monkeypatch.setattr(review, "generate", provider)
    review.worker(run_root, "G-13", "00000", "source-contract")
    for seed in (101, 202, 303, 404, 505):
        review.worker(run_root, "G-13", "00000", "inventory", seed)
        review.worker(run_root, "G-13", "00000", "candidate", seed)
    review.worker(run_root, "G-13", "00000", "comparison")
    original = {
        path: sha256(path)
        for path in run_root.glob("specialist-reviews/G-13/00000/*/attempt-01/*")
        if path.name in {"raw.txt", "review.json", "evidence.json", "request.json"}
    }
    assert review.current_selection(run_root, "G-13", "00000") is not None
    original_measure = review.annotation_geometry.measure

    def measured(root, item, video):
        value = original_measure(root, item, video)
        if "seed-303" in str(video):
            value.update(
                status="fail",
                confident=True,
                issues=[{"severity": "major", "observation": "Measured ring too large"}],
            )
        return value

    monkeypatch.setattr(review.annotation_geometry, "measure", measured)
    monkeypatch.setitem(review.annotation_geometry.POLICY, "version", "test-next-policy")
    assert review.latest_review(run_root, "G-13", "00000", "comparison") is not None
    assert review.current_selection(run_root, "G-13", "00000") is None
    verdict = review.effective_candidate_decision(run_root, "G-13", "00000", 303)
    assert not verdict["automated_acceptance"]
    assert "Measured ring too large" in verdict["major_failures"]
    assert review.effective_candidate_decision(run_root, "G-13", "00000", 404)[
        "automated_acceptance"
    ]
    review.worker(run_root, "G-13", "00000", "comparison")
    selection = review.current_selection(run_root, "G-13", "00000")
    assert not next(c for c in selection["ranking"] if c["seed"] == 303)["automated_acceptance"]
    assert len(requests) == 12
    assert all(sha256(path) == before for path, before in original.items())


def test_new_manual_veto_invalidates_derived_publication_without_new_google_requests(
    run_root, monkeypatch
):
    requests = []

    def provider(request, *args):
        requests.append(request)
        fake_provider(request, *args)

    monkeypatch.setattr(review, "generate", provider)
    native = run_root / "source/native/ground_truth.mp4"
    native.parent.mkdir(parents=True)
    native.write_bytes((run_root / "inputs/G-13/00000/padded.mp4").read_bytes())
    manifest = review.read(run_root / "manifest.json")
    manifest["samples"][0].update(source_prefix="native", source_sha256=sha256(native))
    write_json(run_root / "manifest.json", manifest)
    item = manifest["samples"][0]
    review.worker(run_root, "G-13", "00000", "source-contract")
    for seed in (101, 202, 303, 404, 505):
        review.worker(run_root, "G-13", "00000", "inventory", seed)
        review.worker(run_root, "G-13", "00000", "candidate", seed)
    review.worker(run_root, "G-13", "00000", "comparison")
    original = {
        p: sha256(p)
        for p in run_root.glob("specialist-reviews/**/*")
        if p.name in {"raw.txt", "review.json", "evidence.json"}
    }
    current = review.latest_review(run_root, "G-13", "00000", "candidate", 303)
    value = review.read(current / "review.json")
    identity = next(iter(value["evidence"]["candidates"].values()))["identity"]
    proof = run_root / "preflight/manual-check.json"
    write_json(proof, {"observation": "Wrong opening size"})
    write_json(
        review.manual_veto.path_for(run_root, item, identity),
        {
            "version": review.manual_veto.VERSION,
            "disposition": "reject",
            "family": "G-13",
            "sample": "00000",
            "seed": 303,
            "source_native_sha256": sha256(native),
            "reference_sha256": value["evidence"]["reference_sha256"],
            "video_sha256": identity["video_sha256"],
            "reviewer": "Independent specialist",
            "observed_at_utc": "2026-09-15T05:00:00Z",
            "issues": [
                {
                    "severity": "critical",
                    "start_s": 0,
                    "end_s": 1,
                    "observation": "Wrong opening size",
                }
            ],
            "evidence": [{"path": str(proof.relative_to(run_root)), "sha256": sha256(proof)}],
        },
    )
    assert review.current_selection(run_root, "G-13", "00000") is None
    effective = review.effective_candidate_decision(run_root, "G-13", "00000", 303)
    assert not effective["automated_acceptance"]
    assert effective["technical"]["manual_veto"]["status"] == "applied"
    review.worker(run_root, "G-13", "00000", "comparison")
    selected = review.current_selection(run_root, "G-13", "00000")
    assert not next(c for c in selected["ranking"] if c["seed"] == 303)["automated_acceptance"]
    assert len(requests) == 12
    assert all(sha256(path) == before for path, before in original.items())
    proof.write_text("changed")
    with pytest.raises(ValueError, match="supporting evidence changed"):
        review.effective_candidate_decision(run_root, "G-13", "00000", 303)


def test_blind_order_is_stable_when_manifest_seed_order_changes(run_root):
    manifest, item = review.sample(run_root, "G-13", "00000")
    mapping = review.blind_mapping(run_root, "G-13", "00000", manifest, item)
    manifest["seeds"].reverse()
    assert review.blind_mapping(run_root, "G-13", "00000", manifest, item) == mapping


def test_inline_limit_failure_never_silently_trims_or_subsamples(monkeypatch):
    monkeypatch.setattr(review, "MAX_INLINE_BYTES", 10)
    with pytest.raises(ValueError, match="inline request size"):
        review._request("google", [], "prompt", review.REVIEW_SCHEMA)


def test_invalid_completed_structured_review_is_logged_without_fabricating_fields(
    run_root, monkeypatch
):
    def invalid_provider(request, dest, *args):
        fake_provider(request, dest, *args)
        value = contract()
        value["constraints"].pop()
        write_json(dest / "raw.txt", value)
        response = review.read(dest / "response.json")
        response["output_sha256"] = sha256(dest / "raw.txt")
        write_json(dest / "response.json", response)

    monkeypatch.setattr(review, "generate", invalid_provider)
    with pytest.raises(ValueError, match="unique constraints"):
        review.worker(run_root, "G-13", "00000", "source-contract")
    dest = run_root / "specialist-reviews/G-13/00000/source/attempt-01"
    error = review.read(dest / "validation-error.json")
    assert error["provider_request_completed"] is True
    assert error["automatic_retry"] is False
    assert error["raw_sha256"] == sha256(dest / "raw.txt")
    assert not (dest / "review.json").exists()
    assert len(review.read(dest / "raw.txt")["constraints"]) == 2


def test_independent_inventory_request_contains_only_candidate_media(run_root, monkeypatch):
    captured = []

    def provider(request, *args):
        captured.append(request)
        fake_provider(request, *args)

    monkeypatch.setattr(review, "generate", provider)
    review.worker(run_root, "G-13", "00000", "inventory", 202)
    content = captured[0]["input"][0]["content"]
    videos = [p for p in content if p["type"] == "video"]
    assert len(videos) == 1
    candidate = run_root / "videos/G-13/00000/seed-202/attempt-01/raw.mp4"
    assert base64.b64decode(videos[0]["data"]) == candidate.read_bytes()
    text = " ".join(p.get("text", "") for p in content)
    assert "Move the disk" not in text
    assert "expected source count" not in text
    assert not (run_root / "specialist-reviews/G-13/00000/source").exists()


def marker_frames(root, centers, color=(0, 0, 255)):
    root.mkdir(parents=True)
    frame = np.full((200, 300, 3), 255, np.uint8)
    cv2.imwrite(str(root / "first.png"), frame)
    for center in centers:
        cv2.circle(frame, center, 20, color, 3)
    cv2.imwrite(str(root / "final.png"), frame)


def test_source_aligned_extra_red_annulus_is_vetoed_but_missing_color_abstains(tmp_path):
    source, extra, different = (tmp_path / p for p in ("source", "extra", "different"))
    marker_frames(source, [(50, 50), (220, 150)])
    marker_frames(extra, [(50, 50), (220, 150), (130, 100)])
    marker_frames(different, [(50, 50), (220, 150)], color=(0, 255, 0))
    evidence = review.marker_measurement("G-158", source, extra)
    assert evidence["status"] == "measured"
    assert (evidence["source_count"], evidence["candidate_count"]) == (2, 3)
    assert evidence["issues"][0]["severity"] == "critical"
    assert review.marker_measurement("G-158", source, different)["status"] == "abstained"
    assert review.marker_measurement("G-13", source, extra)["status"] == "abstained"


def test_uncertain_independent_inventory_blocks_otherwise_high_scores():
    evidence = technical() | {"independent_inventory": inventory()}
    evidence["independent_inventory"]["complete"] = False
    verdict = review.decision(assessment(), contract(), evidence)
    assert not verdict["automated_acceptance"]
    assert verdict["critical_uncertainties"]


def test_large_review_payload_fallback_preserves_every_video_frame(run_root, monkeypatch):
    candidate = run_root / "videos/G-13/00000/seed-202/attempt-01/raw.mp4"
    request = review._request("google", [review.media(candidate, "video")], "inspect", {})
    monkeypatch.setattr(review, "MAX_INLINE_BYTES", 1)
    dest = run_root / "proxy-test"
    review.adapt_request_media(request, dest)
    report = review.read(dest / "adaptation.json")
    artifact = report["artifacts"][0]
    assert artifact["type"] == "video"
    assert artifact["frame_count_preserved"] and artifact["full_duration"]
    assert artifact["original_stream"]["frames"] == artifact["sent_stream"]["frames"] == 8
    assert artifact["original_stream"]["fps"] == artifact["sent_stream"]["fps"] == 4
    assert artifact["original_stream"]["duration"] == artifact["sent_stream"]["duration"] == 2
