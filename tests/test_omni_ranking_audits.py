"""Audit corrections must retain raw evidence and reject stale/misattributed inputs."""

import copy
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "omni_ranking_audits",
    Path(__file__).parents[1] / "scripts/eval/finalize_omni_method_ranking.py",
)
audits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audits)


def test_audit_retains_raw_scores_and_does_not_mutate_primary(tmp_path):
    result = {
        "id": "a",
        "sha256": "expected",
        "scores": dict.fromkeys(audits.DIMENSIONS, 4),
        "index": 56.25,
    }
    original = copy.deepcopy(result)
    (tmp_path / "frame.png").write_bytes(b"evidence fixture")
    correction = {
        "id": "a",
        "candidate_sha256": "expected",
        "score_overrides": {"trajectory": 2},
        "reason": "Wrong route",
        "evidence": ["frame.png"],
    }
    output = audits.apply_audits([result], [correction], tmp_path)[0]
    assert result == original
    assert output["raw_scores"]["trajectory"] == 4
    assert output["raw_index"] == 56.25
    assert output["index"] == 18.75
    assert not output["all_dimensions_at_least_four"]
    correction["candidate_sha256"] = "different video"
    with pytest.raises(ValueError, match="hash mismatch"):
        audits.apply_audits([result], [correction], tmp_path)


def test_recipe_aliases_follow_configuration_not_run_label():
    results = [
        {
            "id": "a",
            "configuration_group": "shared",
            "recipe": "Original",
            "timestamp": "2026-09-01",
        },
        {
            "id": "b",
            "configuration_group": "shared",
            "recipe": "Version 10",
            "timestamp": "2026-09-05",
        },
        {
            "id": "c",
            "configuration_group": "different",
            "recipe": "Version 10",
            "timestamp": "2026-09-05",
        },
    ]
    corrected, aliases = audits.canonical_recipes(results)
    assert [r["canonical_recipe"] for r in corrected] == ["Original", "Original", "Version 10"]
    assert len(aliases) == 1
    assert corrected[1]["recipe"] == "Version 10"


def test_unknown_dimension_stays_unscorable_during_audit(tmp_path):
    result = {
        "id": "a",
        "sha256": "expected",
        "scores": dict.fromkeys(audits.DIMENSIONS, 4),
        "index": None,
    }
    result["scores"]["trajectory"] = 0
    output = audits.apply_audits([result], [], tmp_path)[0]
    assert output["index"] is None
    assert not output["all_dimensions_at_least_four"]
