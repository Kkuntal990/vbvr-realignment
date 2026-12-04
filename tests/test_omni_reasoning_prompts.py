"""Data-integrity and task-information regression checks for Omni evaluation prompts."""

import copy
from pathlib import Path

import pytest

from scripts.omni_reasoning.build import INPUT_FIELDS, model_inputs, read_rows, validate_rows
from scripts.omni_reasoning.prompts import revise

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def reviewed():
    return read_rows(ROOT / "configs/omni_reasoning/prompts-r1.jsonl")


def test_complete_frozen_selection_and_instructions(reviewed):
    validate_rows(reviewed, reviewed)
    assert len(reviewed) == 409
    assert len({r["family"] for r in reviewed}) == 97


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "wrong_identity", "wrong_video", "wrong_hash"]
)
def test_rejects_selection_corruption(reviewed, change):
    candidate = copy.deepcopy(reviewed)
    if change == "missing":
        candidate.pop()
    elif change == "duplicate":
        candidate[-1] = candidate[0]
    elif change == "wrong_identity":
        candidate[0]["item_id"] = "G-3/99999"
    elif change == "wrong_video":
        candidate[0]["video"] = candidate[1]["video"]
    else:
        candidate[0]["video_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        validate_rows(candidate, reviewed)


@pytest.mark.parametrize(
    "family,sample,removed",
    [
        ("G-41", "00000", "without visiting any tile more than once"),
        ("G-18", "00000", "moving horizontally first and then vertically"),
        ("O-47", "00000", "Complete in exactly 5 moves."),
        ("O-58", "00002", "and all items to its right out of view"),
        ("O-60", "00001", "and all items to its right out of view"),
        ("O-18", "00000", "1.43"),
        ("O-54", "00002", "60%"),
        ("O-75", "00000", "1.72"),
    ],
)
def test_rejects_loss_of_task_information(reviewed, family, sample, removed):
    candidate = copy.deepcopy(reviewed)
    row = next(r for r in candidate if r["item_id"] == f"{family}/{sample}")
    assert removed in row["prompt"]
    row["prompt"] = row["prompt"].replace(removed, "")
    with pytest.raises(ValueError):
        validate_rows(candidate, reviewed)


def test_conditioning_manifest_excludes_oracles(reviewed):
    contaminated = copy.deepcopy(reviewed)
    for row in contaminated:
        row["solution"] = "An answer that must never become model conditioning"
        row["final_frame"] = "answer.png"
        row["omni_prompt"] = "Solved production instructions"
    safe = model_inputs(contaminated)
    assert len(safe) == 409
    assert all(set(row) == set(INPUT_FIELDS) for row in safe)
    assert all(row["prompt"] == full["prompt"] for row, full in zip(safe, reviewed))


def test_production_review_does_not_change_prompt(reviewed):
    for row in reviewed:
        blender = {"prompt": row["blender_prompt_revised"], "flags": []}
        normal = revise(row, blender)[0]
        poisoned = {
            **row,
            "review_summary": "Choose candidate 2 and move left then right",
            "solution": {"answer": "candidate 2"},
            "omni_prompt": "Narrated answer",
        }
        assert revise(poisoned, blender)[0] == normal == row["prompt"]


def test_restored_facts_are_given_targets_not_move_plans(reviewed):
    rows = {r["item_id"]: r for r in reviewed}
    stacking = rows["O-22/00000"]["prompt"]
    assert "green at the bottom" in stacking and "red at the top" in stacking
    assert "171 degrees" in rows["O-85/00002"]["prompt"]
    assert "uniform speed" in rows["O-85/00002"]["prompt"]
    assert "move the red" not in stacking.lower()


def test_conflicts_keep_required_process_instead_of_granting_gt_credit(reviewed):
    rows = {r["item_id"]: r for r in reviewed}
    assert "simultaneously" in rows["O-36/00003"]["prompt"]
    assert "wave's oscillation" in rows["G-202/00001"]["prompt"]
    assert "all items to its right out of view" in rows["O-60/00002"]["prompt"]
    for key in ["O-36/00003", "G-202/00001", "O-60/00002"]:
        assert any(f["type"] == "gt_process_conflict" for f in rows[key]["flags"])
