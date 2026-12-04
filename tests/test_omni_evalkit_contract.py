"""Guard scope, input authority and non-overclaiming in the Omni scoring contract."""

import copy
import json

import pytest

from scripts.eval.omni_evalkit_contract import (
    CONFIG,
    DATASET_COMMIT,
    PROMPT_SHA256,
    build_contract,
    build_items,
    load_contract,
    load_rows,
    validate_subset,
)
from think_gen.natural_evalkit.specs import FAMILY_SPECS


@pytest.fixture(scope="module")
def rows():
    return load_rows()


def test_all_published_items_have_binding_task_and_no_automatic_exclusions(rows):
    items = build_items(rows)
    assert len(items) == 409
    assert len({r["family"] for r in items}) == 97
    for item, source in zip(items, rows, strict=True):
        assert item["item_id"] == source["item_id"]
        assert item["binding_prompt"] == source["prompt"]
        assert item["flags"] == source["flags"]
        assert item["domain_edits"] == source["domain_edits"]
        assert item["included"]
        assert "validated" != item["reference_semantic_status"]


def test_criterion_weights_and_names_are_inherited_without_claiming_semantic_checks(rows):
    contract = build_contract(rows)
    assert contract["pins"]["dataset_revision"] == DATASET_COMMIT
    assert contract["pins"]["prompt_manifest_sha256"] == PROMPT_SHA256
    assert contract["pins"]["upstream_evalkit_commit"] == "275472f"
    for family, spec in contract["families"].items():
        assert [(c["name"], c["weight"]) for c in spec["criteria"]] == [
            (name, weight) for name, weight, _ in FAMILY_SPECS[family]
        ]
        assert sum(c["weight"] for c in spec["criteria"]) == pytest.approx(1)
        assert spec["validation_status"] == "baseline_unvalidated_on_omni"
        assert all(not c["independent_criterion_measurement"] for c in spec["criteria"])
        assert spec["semantic_requirement_summary"]


def test_reference_conflicts_remain_explicit_without_score_waivers(rows):
    items = build_items(rows)
    conflicts = [c for r in items for c in r["reference_conflicts"]]
    assert len(conflicts) == 37
    assert sum(c["type"] == "gt_process_conflict" for c in conflicts) == 35
    assert sum(c["criterion_link_status"] == "direct_requirement_link" for c in conflicts) == 4
    assert all(c["score_override"] is None and not c["exclusion"] for c in conflicts)
    indexed = {r["item_id"]: r for r in items}
    assert indexed["O-36/00000"]["reference_conflicts"][0]["affected_criteria"] == [
        "synchronization"
    ]
    # Output indices and suffix clearing cannot be silently folded into endpoint comparison.
    for item_id in ["O-30/00004", "O-58/00002", "O-85/00002"]:
        finding = indexed[item_id]["reference_conflicts"][0]
        assert finding["criterion_link_status"] == "needs_adjudication"
        assert not finding["affected_criteria"]


def test_contract_is_exact_checked_in_snapshot(rows):
    assert load_contract() == build_contract(rows)
    artifact = [json.loads(line) for line in (CONFIG / "items-r1.jsonl").read_text().splitlines()]
    assert artifact == build_items(rows)


def test_changed_prompt_manifest_is_rejected(tmp_path):
    path = tmp_path / "prompts.jsonl"
    path.write_text('{"item_id": "G-3/00000", "prompt": "Different task"}\n')
    with pytest.raises(ValueError, match="pinned"):
        load_rows(path)


@pytest.mark.parametrize("change", ["duplicate", "unknown", "revision", "count", "rationale"])
def test_subset_corruption_is_rejected(rows, change):
    subset = json.loads((CONFIG / "subset-r1.json").read_text())
    subset = copy.deepcopy(subset)
    if change == "duplicate":
        subset["item_ids"].append(subset["item_ids"][0])
    elif change == "unknown":
        subset["item_ids"][0] = "G-3/99999"
    elif change == "revision":
        subset["dataset_revision"] = "main"
    elif change == "count":
        subset["item_count"] -= 1
    else:
        subset["selected_items"].pop()
    with pytest.raises(ValueError):
        validate_subset(subset, rows)


def test_subset_covers_adversarial_reference_cases_and_preserves_control_policy(rows):
    subset = json.loads((CONFIG / "subset-r1.json").read_text())
    validate_subset(subset, rows)
    assert subset["item_count"] == 31 and subset["family_count"] == 17
    assert {"G-240/00003", "O-30/00004", "O-58/00002", "O-54/00004"} <= set(subset["item_ids"])
    contract = build_contract(rows)
    assert "not proof of semantic correctness" in contract["control_policy"]["identity"]
    assert "Not automatically a nuisance" in contract["control_policy"]["retiming"]
    assert "Every solution satisfying the prompt" in contract["task_policy"]["allowed_alternatives"]
