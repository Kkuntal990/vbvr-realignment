"""Measured geometry may veto a reference but never overwrites provider evidence."""

import json
import sys
from types import SimpleNamespace

import pytest

from scripts.natural_omni.client import sha256, write_json
from scripts.natural_omni.reference_assessment import assessment


@pytest.mark.parametrize(
    "status,eligible,provider_usable,expected",
    [("fail", True, True, False), ("within_tolerance", True, False, False),
     ("abstain", False, True, True), ("abstain", True, True, False)],
)
def test_measured_veto_and_abstention_preserve_original_response(
    tmp_path, monkeypatch, status, eligible, provider_usable, expected
):
    directory = tmp_path / "image-reviews/G-131/00003/attempt-01"
    original = {
        "usable": provider_usable, "fidelity": 4, "realism": 4,
        "observations": "Provider observation", "correction": "Provider correction",
        "final_state_matches": True,
    }
    write_json(directory / "raw.txt", original)
    original_hash = sha256(directory / "raw.txt")
    write_json(directory / "response.json", {
        "status": "completed", "output_sha256": original_hash,
    })
    reference = tmp_path / "images/G-131/00003/attempt-01/reference.png"
    reference.parent.mkdir(parents=True)
    reference.write_bytes(b"reference bytes")
    write_json(directory / "evidence.json", {
        "image_attempt": str(reference.parent.relative_to(tmp_path)),
        "reference_sha256": sha256(reference),
    })
    write_json(tmp_path / "reference-geometry-policy.json", {"enabled": True, "version": 1})
    calls = []

    def measure(*args, **kwargs):
        calls.append(args)
        return {
            "status": status, "source_eligible": eligible,
            "reason": "Measured geometry evidence", "correction": "Use measured source centers",
        }

    monkeypatch.setitem(
        sys.modules, "scripts.natural_omni.reference_geometry", SimpleNamespace(measure=measure)
    )
    item = {"source_sha256": "native", "source_prefix": "split/task/00003"}
    result = assessment(tmp_path, directory, item)
    assert result["usable"] is expected
    assert sha256(directory / "raw.txt") == original_hash
    assert json.loads((directory / "raw.txt").read_text()) == original
    assert assessment(tmp_path, directory, item) == result
    assert len(calls) == 1
    if status == "fail":
        assert result["correction"] == "Use measured source centers"
        assert result["fidelity"] == 1
