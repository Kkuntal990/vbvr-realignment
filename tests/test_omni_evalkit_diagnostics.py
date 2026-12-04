"""Guard diagnostic resume integrity, coverage, and honest treatment of controls."""

import copy
import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest

from scripts.eval import omni_evalkit_diagnostics as diagnostic
from think_gen.natural_evalkit.dataset import NaturalItem
from think_gen.natural_evalkit.evaluators import clear_reference_cache


def row(control="identity", score=0.9, key="G-39/00002", **updates):
    family, sample = key.split("/")
    return {
        "item_id": key,
        "family": family,
        "sample": sample,
        "split": "In_Domain",
        "control": control,
        "score": score,
        "error": None,
        "measurable": True,
        "reference_flags": [],
        **updates,
    }


def test_cache_requires_one_successful_row_per_requested_control():
    good = [row(), row("frozen", 0.2)]
    assert diagnostic.verify_rows(good, "G-39/00002", ["identity", "frozen"])
    assert not diagnostic.verify_rows(good[:1], "G-39/00002", ["identity", "frozen"])
    assert not diagnostic.verify_rows([good[0], good[0]], "G-39/00002", ["identity", "frozen"])
    assert not diagnostic.verify_rows(good, "G-39/00000", ["identity", "frozen"])
    assert not diagnostic.verify_rows(good, "G-39/00002", ["identity", "identity"])
    assert not diagnostic.verify_rows([], "G-39/00002", [])


@pytest.mark.parametrize("score", [None, float("nan"), float("inf"), -0.1, 1.1, "0.8", True])
def test_bad_scores_cannot_be_reused_as_completed_results(score):
    assert not diagnostic.verify_rows([row(score=score)], "G-39/00002", ["identity"])


def test_runtime_error_forces_retry_even_when_a_score_was_recorded():
    assert not diagnostic.verify_rows(
        [row(error="decoder failed", score=0.0)], "G-39/00002", ["identity"]
    )


def test_not_applicable_requires_explicit_reason_and_no_score():
    na = row("wrong_instance", None, status="not_applicable", reason="no_same_family_sibling")
    assert diagnostic.verify_rows([na], "G-39/00002", ["wrong_instance"])
    for change in [{"reason": ""}, {"reason": None}, {"score": 0.0}, {"error": "failure"}]:
        assert not diagnostic.verify_rows([na | change], "G-39/00002", ["wrong_instance"])


@pytest.fixture
def protocol():
    return {
        "dataset_revision": "abc123",
        "subset_sha256": "subset",
        "contract_sha256": "contract",
        "manifest_sha256": "manifest",
        "source_hashes": {"evaluator.py": "source"},
        "environment": {"opencv": "1", "numpy": "2"},
        "controls": ["identity", "frozen"],
        "seed": 7,
    }


def test_protocol_fingerprint_ignores_mapping_order(protocol):
    reordered = dict(reversed(list(protocol.items())))
    reordered["environment"] = {"numpy": "2", "opencv": "1"}
    assert diagnostic.protocol_fingerprint(protocol) == diagnostic.protocol_fingerprint(reordered)


@pytest.mark.parametrize(
    "key",
    [
        "dataset_revision",
        "subset_sha256",
        "contract_sha256",
        "manifest_sha256",
        "source_hashes",
        "environment",
        "controls",
        "seed",
    ],
)
def test_protocol_change_invalidates_cache_fingerprint(protocol, key):
    changed = copy.deepcopy(protocol)
    changed[key] = "different"
    assert diagnostic.protocol_fingerprint(protocol) != diagnostic.protocol_fingerprint(changed)


def test_json_evidence_is_strict_and_atomic(tmp_path):
    path = tmp_path / "item.json"
    diagnostic.write_json(path, {"old": True})
    diagnostic.write_json(path, {"values": np.array([1.0, np.nan, np.inf]), "count": np.int64(2)})
    assert json.loads(path.read_text()) == {"values": [1.0, None, None], "count": 2}
    assert not path.with_suffix(".json.tmp").exists()


def test_missing_controls_and_worker_errors_are_incomplete_without_inflating_means():
    rows = [row(), row("frozen", 0, error="worker failed")]
    summary = diagnostic.diagnostic_summary(
        rows, ["G-39/00002", "G-39/00000"], ["identity", "frozen"]
    )
    assert summary["status"] == "incomplete"
    assert summary["complete_items"] == 0
    assert summary["expected_control_rows"] == 4
    assert summary["actual_control_rows"] == 2
    assert summary["incomplete_items"] == ["G-39/00000", "G-39/00002"]
    assert len(summary["runtime_errors"]) == 1
    assert summary["legacy_battery"]["control_means_over_families"] == {"identity": 0.9}


def test_na_counts_towards_coverage_and_is_excluded_from_numeric_summaries():
    rows = [
        row(score=0.8),
        row("wrong_instance", None, status="not_applicable", reason="no_same_family_sibling"),
    ]
    summary = diagnostic.diagnostic_summary(rows, ["G-39/00002"], ["identity", "wrong_instance"])
    assert summary["status"] == "diagnostic_complete"
    assert summary["complete_items"] == 1
    assert summary["identity_item_mean"] == 0.8
    assert summary["legacy_battery"]["control_means_over_families"] == {"identity": 0.8}
    assert summary["not_applicable_controls"] == [
        {"item_id": "G-39/00002", "control": "wrong_instance", "reason": "no_same_family_sibling"}
    ]
    assert not summary["runtime_errors"]


def test_invalid_numeric_scores_do_not_poison_report_or_count_as_complete():
    summary = diagnostic.diagnostic_summary([row(score=float("nan"))], ["G-39/00002"], ["identity"])
    assert summary["status"] == "incomplete"
    assert summary["identity_item_mean"] is None
    assert len(summary["invalid_control_rows"]) == 1
    assert summary["legacy_battery"]["control_means_over_families"] == {}
    json.dumps(summary, allow_nan=False)


def test_reference_conflict_self_scores_never_establish_semantic_correctness():
    flags = [{"type": "gt_process_conflict", "detail": "Required stationary object moved."}]
    summary = diagnostic.diagnostic_summary(
        [row(score=1.0, reference_flags=flags)], ["G-39/00002"], ["identity"]
    )
    assert summary["status"] == "diagnostic_complete"
    assert summary["semantic_validation"] == "not_established"
    assert summary["official_mean_score"] is None
    assert summary["known_conflict_identity"] == [
        {"item_id": "G-39/00002", "score": 1.0, "flags": flags}
    ]


def test_unexpected_results_make_scope_incomplete_and_do_not_enter_means():
    summary = diagnostic.diagnostic_summary(
        [row(score=0.8), row(key="G-39/00000", score=0.0)], ["G-39/00002"], ["identity"]
    )
    assert summary["status"] == "incomplete"
    assert len(summary["unexpected_control_rows"]) == 1
    assert summary["identity_item_mean"] == 0.8


def test_unmeasurable_references_remain_visible_in_legacy_diagnostics():
    summary = diagnostic.diagnostic_summary(
        [row(key="G-240/00003", measurable=False)], ["G-240/00003"], ["identity"]
    )
    assert summary["status"] == "diagnostic_complete"
    assert summary["legacy_battery"]["unmeasurable_items"] == ["G-240/00003"]
    assert summary["legacy_battery"]["control_means_over_families"] == {}


def test_small_clip_scores_controls_saves_evidence_and_handles_singleton(monkeypatch, tmp_path):
    video = tmp_path / "reference.mp4"
    video.write_bytes(b"fixture media; decoded frames supplied below")
    flags = [{"type": "gt_process_conflict", "detail": "A deliberately flagged reference."}]
    item = NaturalItem(
        family="G-39",
        sample="00002",
        video_path=str(video),
        prompt="Move the marker.",
        source_prompt="Move the marker.",
        fps=8,
        frames=8,
        video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),
        source_sha256="",
        flags=flags,
        domain="omni",
    )
    bench = SimpleNamespace(get=lambda family, sample: item)
    frames = []
    for index in range(8):
        frame = np.full((32, 32, 3), 180, dtype=np.uint8)
        frame[12:19, 2 + index * 2 : 9 + index * 2] = (20, 30, 220)
        frames.append(frame)
    monkeypatch.setattr(diagnostic, "NaturalBench", lambda root: bench)
    monkeypatch.setattr(diagnostic, "read_frames", lambda path: frames)
    monkeypatch.setattr(diagnostic, "_sibling", lambda bench, item, ref: (None, 2.0))
    clear_reference_cache()
    try:
        result = diagnostic.diagnose_item(
            str(tmp_path), item.key, ["identity", "frozen", "wrong_instance"], 7, str(tmp_path)
        )
    finally:
        clear_reference_cache()
    by_control = {r["control"]: r for r in result["rows"]}
    assert diagnostic.verify_rows(
        result["rows"], item.key, ["identity", "frozen", "wrong_instance"]
    )
    assert by_control["identity"]["score"] > by_control["frozen"]["score"]
    assert by_control["identity"]["reference_flags"] == flags
    assert by_control["wrong_instance"]["status"] == "not_applicable"
    assert by_control["wrong_instance"]["reason"] == "no_same_family_sibling"
    evidence = tmp_path / "evidence" / item.key
    reference = json.loads((evidence / "reference.json").read_text())
    assert reference["flags"] == flags
    assert reference["native_shape"] == [32, 32, 3]
    assert (evidence / "change_mask.png").is_file()
    assert len(reference["track"]) == 8


def test_static_reference_has_explicit_unavailable_displacement_controls(monkeypatch, tmp_path):
    video = tmp_path / "static.mp4"
    video.write_bytes(b"static fixture; decoded frames supplied below")
    item = NaturalItem(
        family="G-240",
        sample="00003",
        video_path=str(video),
        prompt="Add black edges to the pieces without edges.",
        source_prompt="Add black edges to the pieces without edges.",
        fps=4,
        frames=4,
        video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),
        source_sha256="",
        domain="omni",
    )
    frame = np.full((32, 32, 3), 180, dtype=np.uint8)
    frame[10:20, 10:20] = (20, 30, 220)
    frames = [frame.copy() for _ in range(4)]
    bench = SimpleNamespace(get=lambda family, sample: item)
    monkeypatch.setattr(diagnostic, "NaturalBench", lambda root: bench)
    monkeypatch.setattr(diagnostic, "read_frames", lambda path: frames)
    controls = ["identity", "frozen", "shifted_half", "shifted_two"]
    clear_reference_cache()
    try:
        result = diagnostic.diagnose_item(str(tmp_path), item.key, controls, 7, str(tmp_path))
    finally:
        clear_reference_cache()
    assert diagnostic.verify_rows(result["rows"], item.key, controls)
    indexed = {r["control"]: r for r in result["rows"]}
    for name in ["shifted_half", "shifted_two"]:
        assert indexed[name]["status"] == "not_applicable"
        assert indexed[name]["reason"] == "no_valid_displacement_plan"
        assert indexed[name]["score"] is None
    summary = diagnostic.diagnostic_summary(result["rows"], [item.key], controls)
    assert summary["status"] == "diagnostic_complete"
    assert summary["complete_items"] == 1
    assert len(summary["not_applicable_controls"]) == 2
    assert summary["legacy_battery"]["unmeasurable_items"] == [item.key]
    assert not summary["runtime_errors"]
