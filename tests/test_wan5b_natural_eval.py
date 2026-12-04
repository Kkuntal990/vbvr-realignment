"""Guard the revised dataset identity and partial-score reporting contract."""

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts/eval"))
import wan5b_natural_eval as evaluation  # noqa: E402


@pytest.fixture
def inputs(tmp_path):
    from PIL import Image

    image = tmp_path / "first.png"
    Image.new("RGB", (384, 384)).save(image)
    items = []
    for domain, family, sample in evaluation.SELECTION:
        revision = evaluation.REVISIONS[domain]
        pair = f"In-Domain_50/{family}_task/{sample}"
        items.append(
            {
                "key": f"{domain}/{family}/{sample}",
                "domain": domain,
                "record_id": f"{domain}/{revision}/{pair}",
                "paired_item_id": pair,
                "prompt_revision": revision,
                "prompt_text": "Solve.\n",
                "prompt_sha256": evaluation.shared.text_hash("Solve.\n"),
                "first_frame": {"path": "first.png", "sha256": evaluation.sha256(image)},
                "duration_s": 2,
                "frames": 49,
                "source_size": [384, 384],
                "content_box": [0, 0, 768, 768],
            }
        )
    payload = {"items": items, "settings": evaluation.SETTINGS, "sources": {}}
    (tmp_path / "inputs.json").write_text(json.dumps(payload))
    return tmp_path, payload


def test_repaired_release_and_complete_two_domain_scope(inputs):
    path, _ = inputs
    checked = evaluation.validate(path)
    assert len(checked["items"]) == 20
    assert {i["prompt_revision"] for i in checked["items"]} == {"blender-closure-r2", "prompts-r15"}


@pytest.mark.parametrize("mutation", ["stale_revision", "oracle", "missing", "duplicate"])
def test_invalid_new_campaign_inventory_rejected(inputs, mutation):
    path, original = inputs
    payload = copy.deepcopy(original)
    if mutation == "stale_revision":
        payload["items"][0]["prompt_revision"] = "prompts-r1"
    elif mutation == "oracle":
        payload["items"][0]["natural_perception"] = {"expected_target": 1}
    elif mutation == "missing":
        payload["items"].pop()
    else:
        payload["items"][1] = payload["items"][0]
    (path / "inputs.json").write_text(json.dumps(payload))
    with pytest.raises(ValueError):
        evaluation.validate(path)


def test_nulls_remain_in_coverage_and_do_not_become_zeros():
    result = evaluation.numeric_summary(
        [
            {"status": "scored", "score": 0.5},
            {"status": "unmeasurable", "score": None},
            {"status": "missing_prediction", "score": None},
        ]
    )
    assert result["requested"] == 3
    assert result["numeric"] == 1
    assert result["mean_numeric"] == 0.5
    assert evaluation.numeric_summary([])["mean_numeric"] is None


def test_offload_profile_cannot_resume_nonoffloaded_inputs(inputs, monkeypatch):
    path, _ = inputs
    monkeypatch.setitem(evaluation.SETTINGS, "offload", True)
    with pytest.raises(ValueError):
        evaluation.validate(path)


@pytest.mark.parametrize("invalid", [None, "overlap", "fingerprint"])
def test_worker_collection_rejects_mixed_or_duplicate_runs(tmp_path, invalid):
    workers = tmp_path / "workers"
    for index, key in enumerate(["blender/G-131/00000", "photoreal/G-131/00000"]):
        folder = workers / str(index)
        folder.mkdir(parents=True)
        plan = {
            "fingerprint": "same",
            "items": [{"key": "blender/G-131/00000"}, {"key": "photoreal/G-131/00000"}],
            "assigned_keys": [key],
        }
        if index and invalid == "overlap":
            plan["assigned_keys"] = ["blender/G-131/00000"]
        if index and invalid == "fingerprint":
            plan["fingerprint"] = "changed"
        (folder / "generation_plan.json").write_text(json.dumps(plan))
    if invalid:
        with pytest.raises(ValueError):
            evaluation.collect(workers, tmp_path / "combined")
    else:
        evaluation.collect(workers, tmp_path / "combined")
        result = json.loads((tmp_path / "combined/generation_plan.json").read_text())
        assert len(result["assigned_keys"]) == 2
