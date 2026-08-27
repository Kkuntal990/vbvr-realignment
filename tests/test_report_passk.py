"""pass@k estimation and two-family GT agreement on synthetic run trees."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any, Sequence

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import report_ccnf as report  # noqa: E402
import report_passk as passk  # noqa: E402

# --------------------------------------------------------------------------------------
# Synthetic run trees
# --------------------------------------------------------------------------------------


def write_gate(
    seed_dir: Path,
    verdict: str,
    measurements: dict[str, Any] | None = None,
    gate_name: str = "G3",
) -> None:
    """Write a minimal ``gate_ccnf.json`` carrying one gate and its measurements."""
    seed_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "verdict": verdict,
        "gates": [
            {
                "name": gate_name,
                "status": "PASS" if verdict == "ACCEPT" else "FAIL",
                "reason": "",
                "measurements": measurements or {},
            }
        ],
    }
    (seed_dir / "gate_ccnf.json").write_text(json.dumps(payload))


def write_gen(seed_dir: Path, payload: dict[str, Any]) -> None:
    """Write a ``gen_report.json``."""
    seed_dir.mkdir(parents=True, exist_ok=True)
    (seed_dir / "gen_report.json").write_text(json.dumps(payload))


def build_run(
    root: Path,
    plan: dict[str, dict[str, Sequence[bool | None]]],
    *,
    backend: str | None = None,
    item_family_key: bool = True,
    measurements: dict[str, Any] | None = None,
    first_seed: int = 20260826,
) -> Path:
    """Materialise ``{family: {arm: [accept flags]}}`` as a run tree.

    A ``None`` flag makes a seed directory with **no** gate report, which is how a run
    that is still gating looks on disk.

    Args:
        root: Run root to create.
        plan: Accept flags per family and arm, in seed order.
        backend: Backend family to stamp into provenance, or None to omit the field.
        item_family_key: Also write the pre-existing top-level ``family`` item key.
        measurements: G3 measurements written into every ACCEPT gate.
        first_seed: Seed number of the first clip of each arm.

    Returns:
        ``root``.
    """
    for family, arms in plan.items():
        for arm, flags in arms.items():
            for index, flag in enumerate(flags):
                seed = first_seed + index
                seed_dir = root / family / arm / f"seed_{seed}"
                seed_dir.mkdir(parents=True, exist_ok=True)
                gen: dict[str, Any] = {"arm": arm, "seed": seed}
                if item_family_key:
                    gen["family"] = family
                if backend is not None:
                    gen["provenance"] = {"family": backend, "run_name": root.name}
                write_gen(seed_dir, gen)
                if flag is None:
                    continue
                write_gate(
                    seed_dir,
                    "ACCEPT" if flag else "REJECT",
                    measurements if flag else None,
                )
    return root


# --------------------------------------------------------------------------------------
# The estimator
# --------------------------------------------------------------------------------------


def test_pass_at_k_hand_computed() -> None:
    """n=4, c=1 and n=6, c=2 against values computed by hand from C(n-c,k)/C(n,k)."""
    assert passk.unbiased_curve(4, 1) == pytest.approx([0.25, 0.5, 0.75, 1.0])
    # 1 - C(4,k)/C(6,k) for k=1..4, then saturated.
    assert passk.unbiased_curve(6, 2) == pytest.approx(
        [1 - 4 / 6, 1 - 6 / 15, 1 - 4 / 20, 1 - 1 / 15, 1.0, 1.0]
    )
    assert passk.pass_at_k(8, 3, 2) == pytest.approx(1 - 10 / 28)


def test_pass_at_k_edges_are_exact() -> None:
    """c=0 is exactly 0 at every k and c=n is exactly 1 at every k."""
    assert passk.unbiased_curve(8, 0) == [0.0] * 8
    assert passk.unbiased_curve(8, 8) == [1.0] * 8
    assert passk.pass_at_k(1, 1, 1) == 1.0
    assert passk.pass_at_k(1, 0, 1) == 0.0
    # k > n - c saturates: with 6 of 8 accepted, any 3 seeds must contain one.
    assert passk.pass_at_k(8, 6, 3) == 1.0


@pytest.mark.parametrize("n, c, k", [(0, 0, 1), (4, 5, 1), (4, -1, 1), (4, 1, 0), (4, 1, 5)])
def test_pass_at_k_rejects_bad_arguments(n: int, c: int, k: int) -> None:
    """Out-of-range n / c / k raise rather than returning a plausible number."""
    with pytest.raises(ValueError):
        passk.pass_at_k(n, c, k)


def test_ordered_curve_differs_from_unbiased() -> None:
    """The ordered curve is a 0/1 realisation; the estimator is not.

    Two runs with the same c and a different accept ORDER have identical unbiased curves
    and opposite ordered ones -- which is the whole reason both are reported.
    """
    late = [False, False, True, False]
    early = [True, False, False, False]
    assert passk.ordered_curve(late) == [0, 0, 1, 1]
    assert passk.ordered_curve(early) == [1, 1, 1, 1]
    assert passk.unbiased_curve(4, 1) == pytest.approx([0.25, 0.5, 0.75, 1.0])
    assert passk.first_accept_rank(late) == 3
    assert passk.first_accept_rank(early) == 1
    assert passk.first_accept_rank([False, False]) is None


def test_bootstrap_curve_brackets_the_estimate() -> None:
    """The CI is reproducible, ordered, and contains the point estimate."""
    accepted = [True, False, True, False, True, False, False, False]
    first = passk.bootstrap_curve(accepted, 500, random.Random(7))
    second = passk.bootstrap_curve(accepted, 500, random.Random(7))
    assert first == second
    for index, (lo, hi) in enumerate(first):
        assert lo <= hi
        assert lo <= passk.pass_at_k(8, 3, index + 1) <= hi
    assert passk.bootstrap_curve([], 500, random.Random(7)) == []


# --------------------------------------------------------------------------------------
# Reading run trees
# --------------------------------------------------------------------------------------


def test_passk_section_on_a_synthetic_run(tmp_path: Path) -> None:
    """Per family x arm counts and curves come off a real directory tree."""
    root = build_run(
        tmp_path / "run",
        {
            "O-24": {"cause": [True, False, True, False], "nocause": [False, False]},
            "O-32": {"cause": [False] * 4},
        },
    )
    section = passk.build_passk_section(root, iterations=200)
    cause = section["families"]["O-24"]["cause"]
    assert cause["n_gated"] == 4 and cause["accepted"] == 2
    assert cause["pass_at_k"] == pytest.approx([0.5, 1 - 1 / 6, 1.0, 1.0])
    assert cause["ordered_at_k"] == [1, 1, 1, 1]
    assert cause["first_accept_rank"] == 1
    assert cause["best_of_n_gain_pp"] == pytest.approx(50.0)
    assert section["families"]["O-32"]["cause"]["pass_at_k"] == [0.0] * 4
    # nocause exists with 2 seeds; wrong was never generated and must not be invented.
    assert set(section["families"]["O-24"]) == {"cause", "nocause"}
    assert section["families"]["O-32"].keys() == {"cause"}
    assert section["n_gated_seeds"] == 10


def test_partial_run_missing_gate_reports(tmp_path: Path) -> None:
    """An ungated seed dir is excluded from n, never scored as a rejection."""
    root = build_run(tmp_path / "run", {"O-24": {"cause": [True, None, None, False]}})
    section = passk.build_passk_section(root, iterations=0)
    cause = section["families"]["O-24"]["cause"]
    assert cause["n_dirs"] == 4
    assert cause["n_gated"] == 2
    assert cause["n_ungated"] == 2
    assert cause["accepted"] == 1
    assert cause["pass_at_k"] == pytest.approx([0.5, 1.0])
    assert "not gated" in cause["note"]
    assert cause["small_sample"] is True


def test_arm_with_no_gated_seed_reports_nothing(tmp_path: Path) -> None:
    """A family whose seeds are all ungated yields an empty curve, not a zero one."""
    root = build_run(tmp_path / "run", {"O-24": {"cause": [None, None]}})
    cause = passk.build_passk_section(root, iterations=0)["families"]["O-24"]["cause"]
    assert cause["k"] == [] and cause["pass_at_k"] == []
    assert cause["rate"] is None and cause["best_of_n_gain_pp"] is None
    assert passk.passk_markdown(passk.build_passk_section(root, iterations=0))


def test_empty_and_absent_run_roots(tmp_path: Path) -> None:
    """A missing or empty run root produces an empty section, not an exception."""
    for root in (tmp_path / "absent", tmp_path / "empty"):
        if root.name == "empty":
            root.mkdir()
        section = passk.build_passk_section(root, iterations=10)
        assert section["families"] == {}
        assert section["n_gated_seeds"] == 0
        assert all(agg["k"] == [] for agg in section["aggregate"].values())
        assert passk.passk_markdown(section)


def test_aggregate_macro_average_and_family_count(tmp_path: Path) -> None:
    """The macro mean averages families, and reports how many contributed at each k."""
    root = build_run(
        tmp_path / "run",
        {
            "O-24": {"cause": [True, True]},
            "O-32": {"cause": [False, False, False, False]},
        },
    )
    section = passk.build_passk_section(root, iterations=0)
    agg = section["aggregate"]["cause"]
    assert agg["k"] == [1, 2, 3, 4]
    # k=1,2: both families; k=3,4: only O-32 has that many seeds, so the mean drops to 0.
    assert agg["n_families"] == [2, 2, 1, 1]
    assert agg["pass_at_k"] == pytest.approx([0.5, 0.5, 0.0, 0.0])
    # A falling macro mean is an artefact of the family set changing, and must be flagged
    # rather than left to be quoted.
    assert agg["unbalanced"] == [False, False, True, True]
    assert agg["n_families_full"] == 2
    assert agg["best_of_n_gain_k"] == [1, 2]
    assert agg["best_of_n_gain_pp"] == pytest.approx(0.0)
    assert "not comparable with them" in passk.passk_markdown(section)


def test_aggregate_is_balanced_when_every_family_has_the_same_n(tmp_path: Path) -> None:
    """With equal-length arms no k is flagged and the gain spans the whole curve."""
    root = build_run(
        tmp_path / "run",
        {"O-24": {"cause": [True, False, False, False]}, "O-32": {"cause": [False] * 4}},
    )
    section = passk.build_passk_section(root, iterations=0)
    agg = section["aggregate"]["cause"]
    assert agg["unbalanced"] == [False] * 4
    assert agg["n_families"] == [2, 2, 2, 2]
    assert agg["best_of_n_gain_k"] == [1, 4]
    # O-24 climbs 0.25 -> 1.00, O-32 stays 0; the macro mean climbs 0.125 -> 0.5.
    assert agg["pass_at_k"] == pytest.approx([0.125, 0.25, 0.375, 0.5])
    assert agg["best_of_n_gain_pp"] == pytest.approx(37.5)
    assert "!" not in passk.passk_markdown(section).split("| arm | k |")[-1]


def test_arms_filter(tmp_path: Path) -> None:
    """``arms`` restricts both the walk and the aggregate."""
    root = build_run(tmp_path / "run", {"O-24": {"cause": [True, False], "wrong": [True, True]}})
    section = passk.build_passk_section(root, arms=["cause"], iterations=0)
    assert set(section["families"]["O-24"]) == {"cause"}
    assert set(section["aggregate"]) == {"cause"}


# --------------------------------------------------------------------------------------
# Backend family
# --------------------------------------------------------------------------------------


def test_backend_family_ignores_the_item_family_key() -> None:
    """A top-level ``family`` holding an ITEM name is not a backend name.

    ``gen_report.json`` has carried ``"family": "O-24"`` since the first smoke run;
    reading it as the backend would report perfect independence between two runs of the
    same generator.
    """
    assert passk.backend_family({"family": "O-24"}) == passk.UNKNOWN_FAMILY
    assert passk.backend_family({"family": "G-21", "arm": "cause"}) == passk.UNKNOWN_FAMILY
    assert passk.backend_family({"family": "cosmos3-nano"}) == "cosmos3-nano"
    assert passk.backend_family({"provenance": {"family": "magi-1"}}) == "magi-1"
    assert passk.backend_family({"backend_family": "wan2.2-i2v-a14b"}) == "wan2.2-i2v-a14b"
    assert passk.backend_family({"backend": {"family": "cosmos"}}) == "cosmos"
    assert passk.backend_family({"backend": "goal_force_wan"}) == "goal_force_wan"
    assert passk.backend_family(None) == passk.UNKNOWN_FAMILY
    assert passk.backend_family({}) == passk.UNKNOWN_FAMILY
    # provenance wins over a stale top-level item family.
    assert (
        passk.backend_family({"family": "O-24", "provenance": {"family": "cosmos3-nano"}})
        == "cosmos3-nano"
    )


def test_run_backend_families_reports_unknown_and_mixed(tmp_path: Path) -> None:
    """Absent provenance reads ``unknown``; two backends in one root read ``mixed``."""
    plain = build_run(tmp_path / "plain", {"O-24": {"cause": [True, False]}})
    summary = passk.run_backend_families(plain)
    assert summary["family"] == passk.UNKNOWN_FAMILY and summary["known"] is False
    assert "no backend-family field" in summary["detail"]

    named = build_run(
        tmp_path / "named", {"O-24": {"cause": [True, False]}}, backend="cosmos3-nano"
    )
    summary = passk.run_backend_families(named)
    assert summary["family"] == "cosmos3-nano" and summary["known"] is True

    write_gen(
        named / "O-24" / "cause" / "seed_20260827",
        {"family": "O-24", "provenance": {"family": "magi-1"}},
    )
    summary = passk.run_backend_families(named)
    assert summary["family"] == "mixed" and summary["known"] is False


# --------------------------------------------------------------------------------------
# Kappa
# --------------------------------------------------------------------------------------


def test_cohens_kappa_known_matrix() -> None:
    """Textbook 2x2: po=0.70, pe=0.50, kappa=0.40."""
    out = passk.cohens_kappa(both=20, a_only=5, b_only=10, neither=15)
    assert out["n"] == 50
    assert out["observed_agreement"] == pytest.approx(0.70)
    assert out["expected_agreement"] == pytest.approx(0.50)
    assert out["kappa"] == pytest.approx(0.40)


def test_cohens_kappa_perfect_and_worst() -> None:
    """Perfect agreement is 1.0; systematic disagreement is negative."""
    assert passk.cohens_kappa(10, 0, 0, 10)["kappa"] == pytest.approx(1.0)
    assert passk.cohens_kappa(0, 10, 10, 0)["kappa"] == pytest.approx(-1.0)


def test_cohens_kappa_undefined_when_both_runs_are_constant() -> None:
    """Every seed rejected by both runs: chance agreement is 1.0, kappa is undefined.

    This is the live CCNF+ case (three of four families accept nothing), so returning 0.0
    here would put a fake number in the artefact that decides family independence.
    """
    out = passk.cohens_kappa(both=0, a_only=0, b_only=0, neither=8)
    assert out["kappa"] is None
    assert out["observed_agreement"] == pytest.approx(1.0)
    assert "undefined" in out["note"]
    empty = passk.cohens_kappa(0, 0, 0, 0)
    assert empty["kappa"] is None and empty["n"] == 0


# --------------------------------------------------------------------------------------
# Final-state signatures
# --------------------------------------------------------------------------------------


def make_gate(measurements: dict[str, Any], verdict: str = "ACCEPT") -> Any:
    """Summarise an in-memory gate payload the way :func:`read_gate` would."""
    from ccnf_postprocess import summarise_gate

    return summarise_gate(
        {
            "verdict": verdict,
            "gates": [{"name": "G3", "status": "PASS", "measurements": measurements}],
        }
    )


def test_answer_signature_splits_discrete_from_continuous() -> None:
    """Discrete outcome fields are the answer; floats are reported as deltas."""
    sig = passk.answer_signature(
        make_gate(
            {
                "final_states": {"1": "FALLEN", "2": "STANDING"},
                "fallen": [1],
                "final_centroid": [100.0, 50.0],
                "endpoint_error_px": 12.0,
                "track": [[1, 2]],
            }
        )
    )
    assert sig["has_discrete"] is True
    assert set(sig["discrete"]) == {"G3.final_states", "G3.fallen"}
    assert set(sig["continuous"]) == {"G3.final_centroid", "G3.endpoint_error_px"}
    assert "G3.track" not in sig["continuous"]
    assert passk.answer_signature(None)["has_discrete"] is False


def test_compare_signatures_match_mismatch_and_incomparable() -> None:
    """Exact equality on discrete fields, L2 distance on centroids, None when neither."""
    left = passk.answer_signature(make_gate({"fallen": [1, 2], "final_centroid": [0.0, 0.0]}))
    same = passk.answer_signature(make_gate({"fallen": [1, 2], "final_centroid": [3.0, 4.0]}))
    other = passk.answer_signature(make_gate({"fallen": [1], "final_centroid": [3.0, 4.0]}))

    ok = passk.compare_signatures(left, same)
    assert ok["match"] is True and ok["mismatched_keys"] == []
    assert ok["continuous_delta"]["G3.final_centroid.distance_px"] == pytest.approx(5.0)

    bad = passk.compare_signatures(left, other)
    assert bad["match"] is False and bad["mismatched_keys"] == ["G3.fallen"]

    blank = passk.compare_signatures(
        passk.answer_signature(make_gate({"endpoint_error_px": 1.0})),
        passk.answer_signature(make_gate({"endpoint_error_px": 4.0})),
    )
    assert blank["match"] is None
    assert blank["continuous_delta"]["G3.endpoint_error_px.abs_delta"] == pytest.approx(3.0)
    assert "analytic answer" in blank["detail"]


# --------------------------------------------------------------------------------------
# Two-family agreement
# --------------------------------------------------------------------------------------


def test_agreement_confusion_kappa_and_final_states(tmp_path: Path) -> None:
    """The 2x2, kappa and the final-state comparison over two paired run trees."""
    answer = {"final_states": {"1": "FALLEN"}, "final_centroid": [10.0, 10.0]}
    a = build_run(
        tmp_path / "wan",
        {"O-24": {"cause": [True, True, False, False]}},
        backend="wan2.2-i2v-a14b",
        measurements=answer,
    )
    b = build_run(
        tmp_path / "cosmos",
        {"O-24": {"cause": [True, False, True, False]}},
        backend="cosmos3-nano",
        measurements=answer,
    )
    section = passk.build_agreement_section(a, b, iterations=200)
    assert section["confusion"] == {
        "both_accept": 1,
        "a_only": 1,
        "b_only": 1,
        "both_reject": 1,
        "n": 4,
    }
    assert section["kappa"]["observed_agreement"] == pytest.approx(0.5)
    assert section["kappa"]["kappa"] == pytest.approx(0.0)
    assert section["final_state"] == {
        "both_accepted": 1,
        "match": 1,
        "mismatch": 0,
        "not_comparable": 0,
    }
    assert section["family_independence"]["status"] == "SHOWN"
    assert section["coverage"]["paired"] is True
    assert section["per_family"]["O-24"]["agreement"] == pytest.approx(0.5)
    assert passk.agreement_markdown(section)


def test_agreement_detects_a_final_state_mismatch(tmp_path: Path) -> None:
    """Both backends accept the same seed but read a different answer."""
    a = build_run(
        tmp_path / "a",
        {"O-24": {"cause": [True]}},
        backend="wan",
        measurements={"final_states": {"1": "FALLEN", "2": "FALLEN"}},
    )
    b = build_run(
        tmp_path / "b",
        {"O-24": {"cause": [True]}},
        backend="cosmos",
        measurements={"final_states": {"1": "FALLEN", "2": "STANDING"}},
    )
    section = passk.build_agreement_section(a, b, iterations=0)
    assert section["final_state"]["mismatch"] == 1
    assert section["items"][0]["final_state"]["mismatched_keys"] == ["G3.final_states"]
    assert "G3.final_states" in passk.agreement_markdown(section)


def test_agreement_flags_unverified_and_same_family(tmp_path: Path) -> None:
    """Independence is UNVERIFIED without provenance and SAME_FAMILY when it matches."""
    plain_a = build_run(tmp_path / "pa", {"O-24": {"cause": [True, False]}})
    plain_b = build_run(tmp_path / "pb", {"O-24": {"cause": [True, False]}})
    unverified = passk.build_agreement_section(plain_a, plain_b, iterations=0)
    assert unverified["family_independence"]["status"] == "UNVERIFIED"
    assert "asserted by whoever chose the roots" in unverified["family_independence"]["detail"]

    same_a = build_run(tmp_path / "sa", {"O-24": {"cause": [True]}}, backend="wan")
    same_b = build_run(tmp_path / "sb", {"O-24": {"cause": [True]}}, backend="wan")
    same = passk.build_agreement_section(same_a, same_b, iterations=0)
    assert same["family_independence"]["status"] == "SAME_FAMILY"


def test_agreement_on_partial_and_unpaired_runs(tmp_path: Path) -> None:
    """Items present on only one side are listed, not silently dropped or counted."""
    a = build_run(
        tmp_path / "a",
        {"O-24": {"cause": [True, False]}, "O-32": {"cause": [False]}},
        backend="wan",
    )
    b = build_run(tmp_path / "b", {"O-24": {"cause": [True, None]}}, backend="cosmos")
    section = passk.build_agreement_section(a, b, iterations=0)
    assert section["confusion"]["n"] == 1
    assert section["coverage"]["only_in_a"] == [
        "O-24/cause/seed_20260827",
        "O-32/cause/seed_20260826",
    ]
    assert section["coverage"]["only_in_b"] == []
    assert section["coverage"]["paired"] is False
    assert "NOT a fully paired comparison" in passk.agreement_markdown(section)


def test_agreement_with_no_common_items(tmp_path: Path) -> None:
    """Disjoint run trees give kappa None and an empty confusion, not a crash."""
    a = build_run(tmp_path / "a", {"O-24": {"cause": [True]}}, backend="wan")
    b = build_run(tmp_path / "b", {"O-32": {"cause": [True]}}, backend="cosmos")
    section = passk.build_agreement_section(a, b, iterations=50)
    assert section["confusion"]["n"] == 0
    assert section["kappa"]["kappa"] is None
    assert section["kappa"]["ci"] is None
    assert passk.agreement_markdown(section)


def test_agreement_kappa_ci_is_reproducible(tmp_path: Path) -> None:
    """The family-clustered kappa CI is seeded, so two calls agree."""
    a = build_run(
        tmp_path / "a",
        {"O-24": {"cause": [True, False, True, False]}, "O-32": {"cause": [True, False]}},
        backend="wan",
    )
    b = build_run(
        tmp_path / "b",
        {"O-24": {"cause": [True, True, False, False]}, "O-32": {"cause": [False, False]}},
        backend="cosmos",
    )
    first = passk.build_agreement_section(a, b, iterations=300)["kappa"]
    second = passk.build_agreement_section(a, b, iterations=300)["kappa"]
    assert first["ci"] == second["ci"]
    assert first["ci"] is not None and first["ci"][0] <= first["ci"][1]
    assert first["ci_iterations"] == 300
    assert 0 < first["ci_resolved_draws"] <= 300


def test_kappa_ci_counts_dropped_degenerate_draws(tmp_path: Path) -> None:
    """Resamples where both runs are constant have no kappa and are counted, not hidden.

    With one accept in eight items most clustered resamples come back all-reject, so a CI
    that silently used only the survivors would be a selected sample.
    """
    a = build_run(tmp_path / "a", {"O-24": {"cause": [True] + [False] * 7}}, backend="wan")
    b = build_run(tmp_path / "b", {"O-24": {"cause": [False] * 8}}, backend="cosmos")
    kappa = passk.build_agreement_section(a, b, iterations=200)["kappa"]
    assert kappa["ci_iterations"] == 200
    assert kappa["ci_resolved_draws"] < 200
    assert "were dropped" in kappa["ci_note"]
    assert "were dropped" in passk.agreement_markdown(
        passk.build_agreement_section(a, b, iterations=200)
    )


# --------------------------------------------------------------------------------------
# report_ccnf wiring
# --------------------------------------------------------------------------------------


def test_report_ccnf_gains_passk_without_changing_its_decisions(tmp_path: Path) -> None:
    """The new sections are additive: existing keys and the PROMOTE / K rules stand."""
    root = build_run(
        tmp_path / "run",
        {
            "O-24": {
                "cause": [True, True, False, False, False, False, False, False],
                "wrong": [False] * 4,
                "nocause": [False] * 4,
            }
        },
    )
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"all_correct": True, "correct": 39, "total": 39}))
    expected = {"cause": 8, "wrong": 4, "nocause": 4}

    baseline = report.build_report(root, controls, expected, None, "cafe0000")
    for key in ("run", "families", "kills", "controls", "provenance", "expected_seeds"):
        assert key in baseline
    assert baseline["families"]["O-24"]["decision"]["status"] == "PROMOTE"
    assert baseline["kills"]["K2"]["status"] == "NOT_TRIGGERED"

    assert baseline["agreement"] is None
    section = baseline["passk"]
    assert section["families"]["O-24"]["cause"]["accepted"] == 2
    assert section["families"]["O-24"]["cause"]["pass_at_k"][0] == pytest.approx(0.25)
    assert section["families"]["O-24"]["cause"]["pass_at_k"][-1] == pytest.approx(1.0)
    assert section["families"]["O-24"]["cause"]["best_of_n_gain_pp"] == pytest.approx(75.0)

    table = report.markdown_table(baseline)
    assert "pass@k" in table and "PROMOTE" in table and "| kill | status | detail |" in table


def test_report_ccnf_agreement_section_when_a_second_root_is_given(tmp_path: Path) -> None:
    """``--compare-run-root`` adds ``agreement`` and its Markdown, and nothing else."""
    plan = {"O-24": {"cause": [True, False], "wrong": [False] * 2, "nocause": [False] * 2}}
    a = build_run(tmp_path / "a", plan, backend="wan2.2-i2v-a14b")
    b = build_run(tmp_path / "b", plan, backend="cosmos3-nano")
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"all_correct": True}))

    expected = {"cause": 8, "wrong": 4, "nocause": 4}
    baseline = report.build_report(a, controls, expected, None, "x")
    out = report.build_report(a, controls, expected, None, "x", b, 100, 1)

    assert out["agreement"]["family_independence"]["status"] == "SHOWN"
    assert out["agreement"]["confusion"]["n"] == 6
    # Additive: passing a compare root changes nothing a caller already quotes.
    for key in ("families", "kills", "controls", "provenance", "expected_seeds", "n_seed_dirs"):
        assert out[key] == baseline[key]
    table = report.markdown_table(out)
    assert "Two-family GT agreement" in table


def test_report_passk_cli_writes_json_and_markdown(tmp_path: Path) -> None:
    """The CLI round-trips to disk on a local mirror tree."""
    root = build_run(tmp_path / "smoke", {"O-24": {"cause": [True, False, False]}})
    out_json, out_md = tmp_path / "passk.json", tmp_path / "passk.md"
    passk.main(
        [
            "--run-root",
            str(root),
            "--out",
            str(out_json),
            "--markdown",
            str(out_md),
            "--bootstrap",
            "50",
        ]
    )
    payload = json.loads(out_json.read_text())
    assert payload["passk"]["families"]["O-24"]["cause"]["accepted"] == 1
    assert "agreement" not in payload
    assert "pass@k" in out_md.read_text()


def test_resolve_run_root_prefers_an_explicit_path(tmp_path: Path) -> None:
    """``--run`` is shorthand for the cluster runs root; ``--run-root`` always wins."""
    assert passk.resolve_run_root(None, "smoke-v1") == passk.RUNS_ROOT / "smoke-v1"
    assert passk.resolve_run_root(tmp_path, "smoke-v1") == tmp_path
    assert passk.resolve_run_root(None, None) is None


def test_cli_requires_a_run_root() -> None:
    """Neither flag given is an argparse error, not a walk of the current directory."""
    with pytest.raises(SystemExit):
        passk.parse_args([])
