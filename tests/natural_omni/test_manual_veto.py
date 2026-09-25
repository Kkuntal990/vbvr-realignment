"""Manual evidence can only reject an exact media version with unchanged proof."""

import copy

import pytest

from scripts.natural_omni import manual_veto as veto
from scripts.natural_omni.client import sha256, write_json


@pytest.fixture
def case(tmp_path):
    source = tmp_path / "source/source-prefix/ground_truth.mp4"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"exact native source")
    proof = tmp_path / "preflight/manual-observation.json"
    write_json(proof, {"observed": "Top squares grew and moved down"})
    item = {
        "family": "G-131",
        "sample": "00000",
        "source_prefix": "source-prefix",
        "source_sha256": sha256(source),
    }
    identity = {"seed": 303, "video_sha256": "a" * 64}
    record = {
        "version": veto.VERSION,
        "disposition": "reject",
        "family": "G-131",
        "sample": "00000",
        "seed": 303,
        "source_native_sha256": sha256(source),
        "reference_sha256": "b" * 64,
        "video_sha256": "a" * 64,
        "reviewer": "Independent specialist",
        "observed_at_utc": "2026-09-15T05:00:00Z",
        "issues": [
            {
                "severity": "critical",
                "start_s": 0,
                "end_s": 2,
                "observation": "Top squares grew and moved down",
            }
        ],
        "evidence": [{"path": str(proof.relative_to(tmp_path)), "sha256": sha256(proof)}],
    }
    return tmp_path, item, identity, record, proof


def test_absent_veto_has_no_positive_certification(case):
    root, item, identity, _, _ = case
    value = veto.evaluate(root, item, identity, "b" * 64)
    assert value["status"] == "absent" and value["issues"] == []
    assert not value["quality_certified"]
    assert "automated_acceptance" not in value


def test_exact_rejection_pins_proof_and_is_not_reused_for_new_reference(case):
    root, item, identity, record, _ = case
    write_json(veto.path_for(root, item, identity), record)
    applied = veto.evaluate(root, item, identity, "b" * 64)
    assert applied["status"] == "applied" and applied["issues"]
    assert veto.dependency_pins(applied)["manual_veto_evidence_sha256"]
    assert veto.evaluate(root, item, identity, "c" * 64)["status"] == "not_applicable"
    changed = {**item, "source_sha256": "d" * 64}
    assert veto.evaluate(root, changed, identity, "b" * 64)["status"] == "not_applicable"
    assert (
        veto.evaluate(root, item, {**identity, "video_sha256": "e" * 64}, "b" * 64)["status"]
        == "absent"
    )


@pytest.mark.parametrize("change", ["approve", "missing_proof", "tampered_proof", "wrong_video"])
def test_positive_dispositions_and_corrupted_evidence_fail_closed(case, change):
    root, item, identity, original, proof = case
    record = copy.deepcopy(original)
    if change == "approve":
        record["disposition"] = "accept"
    elif change == "missing_proof":
        record["evidence"] = []
    elif change == "tampered_proof":
        proof.write_text("changed")
    else:
        record["video_sha256"] = "c" * 64
    write_json(veto.path_for(root, item, identity), record)
    with pytest.raises(veto.ManualVetoError):
        veto.evaluate(root, item, identity, "b" * 64)


def test_modified_native_source_cannot_keep_manual_provenance_current(case):
    root, item, identity, record, _ = case
    write_json(veto.path_for(root, item, identity), record)
    (root / "source/source-prefix/ground_truth.mp4").write_bytes(b"different source")
    with pytest.raises(veto.ManualVetoError, match="native source pin changed"):
        veto.evaluate(root, item, identity, "b" * 64)
