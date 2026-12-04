"""Reject provenance drift and keep missing measurements out of numeric means."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts/eval"))
import score_natural_checkpoint_campaign as collector


def test_summary_retains_null_denominator_and_zero_score():
    summary = collector.summarize(
        [
            {"status": "scored", "score": 0.0},
            {"status": "scored", "score": 1.0},
            {"status": "generation_failed", "score": None},
            {"status": "unmeasurable", "score": None},
        ]
    )
    assert summary["requested"] == 4
    assert summary["numeric"] == 2
    assert summary["mean_numeric"] == 0.5
    assert (
        collector.summarize([{"status": "missing_prediction", "score": None}])["mean_numeric"]
        is None
    )
    with pytest.raises(ValueError):
        collector.summarize([{"status": "unmeasurable", "score": 0}])
    with pytest.raises(ValueError):
        collector.summarize([{"status": "scored", "score": float("nan")}])


@pytest.fixture
def attempt(tmp_path):
    item = {
        "record_id": "item1",
        "key": "blender/G-131/00000",
        "prompt_sha256": "p",
        "first_frame": {"sha256": "f"},
        "frames": 49,
        "content_box": [0, 0, 384, 384],
    }
    config = {
        "configuration_id": "wan-test",
        "artifacts": [{"lfs": {"sha256": "a"}}, {"lfs": {"sha256": "b"}}],
    }
    payload, sources, identity = {"test": 1}, {"script.py": "hash"}, {"models": {}}
    fingerprint = collector.digest([payload, identity, sources])
    worker = {
        "source_hashes": sources,
        "model_identity": identity,
        "settings": collector.SETTINGS,
        "fingerprint": fingerprint,
    }
    (tmp_path / "workers").mkdir()
    (tmp_path / "workers/job.json").write_text(json.dumps(worker))
    record = {
        **item,
        "first_frame_sha256": "f",
        "configuration": "wan-test",
        "job": "job",
        "fingerprint": fingerprint,
        "seed": 1,
        "status": "generation_failed",
        "error": "OOM",
        "adapter_audit": [
            {
                "sha256": h,
                "pairs_attached": 400,
                "all_tensor_values_verified": True,
                "merge_strength": 1.0,
            }
            for h in ["a", "b"]
        ],
    }
    path = tmp_path / "wan-test/records/blender/G-131/00000.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(record))
    return item, config, tmp_path, payload, sources, path


def test_failed_attempt_is_preserved_and_absent_is_missing(attempt):
    *args, path = attempt
    result = collector.prediction(*args)
    assert result["status"] == "generation_failed" and result["error"] == "OOM"
    path.unlink()
    assert collector.prediction(*args)["status"] == "missing_prediction"


@pytest.mark.parametrize("field", ["prompt_sha256", "configuration", "fingerprint", "seed"])
def test_receipt_drift_rejected(attempt, field):
    *args, path = attempt
    record = json.loads(path.read_text())
    record[field] = "changed"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        collector.prediction(*args)


def test_partial_adapter_rejected(attempt):
    *args, path = attempt
    record = json.loads(path.read_text())
    record["adapter_audit"][0]["pairs_attached"] = 399
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="attachment"):
        collector.prediction(*args)
