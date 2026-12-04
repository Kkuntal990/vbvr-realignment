"""Protect archive ranking against missing evidence, cherry picking and case mix."""

import pytest

from think_gen.omni_ranking.cohort import classify, flatten
from think_gen.omni_ranking.review import validate_rating
from think_gen.omni_ranking.scoring import (
    DIMENSIONS,
    aggregate,
    matched_comparisons,
    transfer_index,
)


def sample(identifier, family, group, score, **extra):
    return {
        "id": identifier,
        "family": family,
        "configuration_group": group,
        "pipeline": "method",
        "model": "fixed",
        "scope": "full_sequence",
        "kind": "original_generation",
        "index": score,
        "scores": dict.fromkeys(DIMENSIONS, 4),
        **extra,
    }


def test_appearance_cannot_rescue_missing_or_wrong_trajectory():
    scores = dict.fromkeys(DIMENSIONS, 5)
    assert transfer_index(scores) == 100
    scores["trajectory"] = 1
    assert transfer_index(scores) == 0
    scores["trajectory"] = 0
    assert transfer_index(scores) is None
    del scores["trajectory"]
    assert transfer_index(scores) is None


def test_all_repeats_included_but_repeats_do_not_overweight_configuration():
    data = [
        sample("a", "A", "same", 0),
        sample("b", "A", "same", 100),
        sample("c", "A", "other", 100),
    ]
    row = aggregate(data, "pipeline")[0]
    assert row["index"] == 75
    assert row["videos"] == 3 and row["configurations"] == 2


def test_family_macro_and_diagnostic_derivative_exclusion():
    data = [sample(str(i), "A", str(i), 100) for i in range(9)]
    data += [
        sample("b", "B", "b", 0),
        sample("diagnostic", "A", "d", 0, scope="first_leg_diagnostic"),
        sample("correction", "A", "e", 0, kind="local_derivative"),
    ]
    row = aggregate(data, "pipeline")[0]
    assert row["index"] == 50 and row["videos"] == 10


def test_unresolved_rating_does_not_become_zero_or_best_seed():
    row = aggregate([sample("a", "A", "a", 60), sample("b", "A", "b", None)], "pipeline")[0]
    assert row["index"] == 60 and row["evaluated"] == 1 and row["videos"] == 2


def test_pairwise_comparison_uses_shared_families_only():
    rows = [
        {"method": "A", "family_indices": {"shared": 30, "easy": 100}},
        {"method": "B", "family_indices": {"shared": 40, "hard": 0}},
    ]
    comparison = matched_comparisons(rows)[0]
    assert comparison["families"] == ["shared"]
    assert comparison["difference_left_minus_right"] == -10


def test_input_method_is_not_inferred_from_run_title_alone():
    run = "natural-omni-five-families-two-seeds"
    assert (
        classify(run, "polished", [{"type": "text", "text": "ABSTRACT GEOMETRY REFERENCE"}])[0]
        == "abstract_frame_abstract_video"
    )
    assert (
        classify(run, "polished", [{"type": "text", "text": "photographed setting"}])[0]
        == "natural_frame_abstract_video"
    )
    assert (
        classify("natural-omni-role-probe", "first_frame", [])[0] == "natural_frame_abstract_video"
    )
    assert flatten(
        [{"type": "user_input", "content": [{"type": "image", "role": "FIRST_FRAME"}]}]
    ) == [{"type": "image", "role": "FIRST_FRAME"}]


def test_ratings_require_real_evidence_times_and_valid_scale():
    for invalid in [
        {"score": 6, "reason": "test", "candidate_times": [0]},
        {"score": 4, "reason": "test", "candidate_times": []},
        {"score": 4, "reason": "test", "candidate_times": [12]},
    ]:
        with pytest.raises(ValueError):
            validate_rating(invalid, 6)
    validate_rating({"score": 0, "reason": "Not visible", "candidate_times": []}, 6)
    validate_rating(
        {"score": 4, "reason": "Consistent appearance throughout", "candidate_times": []},
        6,
        require_times=False,
    )
