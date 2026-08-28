"""Two-column (strict vs scored-surface) endpoint reporting on synthetic run trees.

The synthetic evaluator audit written here mirrors the real
``/outputs/analysis/evaluator_audit.json`` (schema ``vbvr-evaluator-audit/v1``) field for
field, so a change to the field names the reporter reads fails a test instead of silently
degrading every clip to ``family_not_in_audit``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import ccnf_items  # noqa: E402
import report_endpoint as endpoint  # noqa: E402
from ccnf_postprocess import iter_seed_dirs  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "k8s" / "natural-alt" / "job-ccnf-endpoint.yaml"


# --------------------------------------------------------------------------------------
# Fixtures / builders
# --------------------------------------------------------------------------------------


def write_gate(seed_dir: Path, statuses: dict[str, str], verdict: str | None = None) -> None:
    """Write a ``gate_ccnf.json`` carrying one report per gate.

    Args:
        seed_dir: Seed directory.
        statuses: Gate name to status.
        verdict: Explicit top-level verdict; derived from the statuses when None.
    """
    seed_dir.mkdir(parents=True, exist_ok=True)
    if verdict is None:
        verdict = endpoint.combine_statuses(statuses)
    payload = {
        "verdict": verdict,
        "family": seed_dir.parents[1].name,
        "gates": [
            {"name": name, "status": status, "reason": "", "measurements": {}}
            for name, status in statuses.items()
        ],
        "gate_statuses": dict(statuses),
    }
    (seed_dir / "gate_ccnf.json").write_text(json.dumps(payload))


def write_seed(
    run_root: Path,
    family: str,
    arm: str,
    seed: int,
    statuses: dict[str, str] | None,
    verdict: str | None = None,
) -> Path:
    """Create one seed directory, gated when ``statuses`` is given."""
    seed_dir = run_root / family / arm / f"seed_{seed}"
    seed_dir.mkdir(parents=True, exist_ok=True)
    (seed_dir / "gen_report.json").write_text(
        json.dumps({"arm": arm, "seed": seed, "status": "generated"})
    )
    if statuses is not None:
        write_gate(seed_dir, statuses, verdict)
    return seed_dir


def write_audit(path: Path, rows: Sequence[dict[str, Any]], schema: str | None = None) -> Path:
    """Write a synthetic ``evaluator_audit.json``."""
    payload = {
        "schema": endpoint.AUDIT_SCHEMA if schema is None else schema,
        "generated_from": {
            "evalkit_root": "/outputs/tools/VBVR-EvalKit",
            "entry_method": "_evaluate_task_specific",
            "file_sha256": {"In_Domain_50_part1.py": "a0" * 32},
        },
        "families": list(rows),
        "corpus": {"frame_class_counts": {"first_and_final": 42, "all_frames": 16}},
    }
    path.write_text(json.dumps(payload))
    return path


def audit_row(family: str, frame_class: str, **extra: Any) -> dict[str, Any]:
    """One audit family row with the real v1 field names."""
    row: dict[str, Any] = {
        "family": family,
        "task_dir": f"{family}_data-generator",
        "split": "In_Domain",
        "frame_class": frame_class,
        "frame_class_including_gt": frame_class,
        "reads_gt_video": False,
        "compares_whole_frame_pixels": False,
        "colour_dependence": "hardcoded_colour",
        "bench_samples": 5,
        "answer_bearing_surface": "synthetic",
    }
    row.update(extra)
    return row


@pytest.fixture()
def run_tree(tmp_path: Path) -> Path:
    """A run with one endpoint-only family (O-24) and one whole-clip family (O-32)."""
    run = tmp_path / "endpoint-v1"
    # O-24 is endpoint-only in this fixture: G2 fails on seed 1 only.
    write_seed(run, "O-24", "endpoint", 20260828, {"G1": "PASS", "G2": "FAIL", "G3": "PASS"})
    write_seed(run, "O-24", "endpoint", 20260829, {"G1": "PASS", "G2": "PASS", "G3": "FAIL"})
    write_seed(run, "O-24", "endpoint_cause", 20260828, {"G1": "PASS", "G2": "PASS", "G3": "PASS"})
    # O-32 reads every frame, so its G2 failure must stay decisive under both rules.
    write_seed(
        run,
        "O-32__physics_ramp",
        "endpoint",
        20260828,
        {"G1": "PASS", "G2": "FAIL", "G3": "PASS"},
    )
    # An ungated clip: generated but never judged.
    write_seed(run, "O-15", "endpoint", 20260828, None)
    return run


@pytest.fixture()
def audit_path(tmp_path: Path) -> Path:
    """A synthetic audit matching the fixture run."""
    return write_audit(
        tmp_path / "evaluator_audit.json",
        [
            audit_row("O-24", "first_and_final"),
            audit_row("O-32", "all_frames"),
            audit_row("O-15", "all_frames", reads_gt_video=True),
        ],
    )


def clips_by_key(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Index the report's clip rows by run key."""
    return {clip["key"]: clip for clip in report["clips"]}


# --------------------------------------------------------------------------------------
# Walk + helpers
# --------------------------------------------------------------------------------------


def test_endpoint_arms_are_visible_to_the_ccnf_walk(run_tree: Path) -> None:
    """The shared walk must see the endpoint arms.

    They were invisible until ``ARM_ALIASES`` learned them (2026-08-28): every consumer --
    ``gate_ccnf.gate_run_tree``, ``report_ccnf``, ``report_passk``, the gallery -- routes
    through ``iter_seed_dirs``, so a missing alias silently blanked all of them on an
    endpoint run rather than erroring.  This module's own walk is kept because it orders
    the endpoint arms first and can filter by arm.
    """
    assert {s.arm for s in iter_seed_dirs(run_tree)} == {"endpoint", "endpoint_cause"}
    found = endpoint.iter_endpoint_seed_dirs(run_tree)
    assert {s.arm for s in found} == {"endpoint", "endpoint_cause"}
    assert len(found) == 5


def test_walk_orders_endpoint_arms_first_and_filters(run_tree: Path) -> None:
    """Ordering is family, then endpoint arms before the CCNF arms, then seed."""
    write_seed(run_tree, "O-24", "cause", 20260828, {"G1": "PASS", "G3": "PASS"})
    arms = [s.arm for s in endpoint.iter_endpoint_seed_dirs(run_tree, families=["O-24"])]
    assert arms == ["endpoint", "endpoint", "endpoint_cause", "cause"]
    only = endpoint.iter_endpoint_seed_dirs(run_tree, arms=["endpoint_cause"])
    assert [s.key for s in only] == ["O-24/endpoint_cause/seed_20260828"]


def test_walk_on_a_missing_root_is_empty(tmp_path: Path) -> None:
    """A run root that does not exist yields nothing rather than raising."""
    assert endpoint.iter_endpoint_seed_dirs(tmp_path / "nope") == []


def test_normalise_arm_and_bench_family() -> None:
    """Arm aliases fold together; a variant key reduces to its bench family."""
    assert endpoint.normalise_arm("endpoint-cause") == "endpoint_cause"
    assert endpoint.normalise_arm("ENDPOINT") == "endpoint"
    assert endpoint.normalise_arm("wrong_cause") == "wrong"
    assert endpoint.normalise_arm("something_else") == "something_else"
    assert endpoint.bench_family("O-32__physics_ramp") == "O-32"
    assert endpoint.bench_family("O-24") == "O-24"


def test_combine_statuses_matches_gate_ccnf() -> None:
    """FAIL beats AMBIGUOUS beats PASS; SKIPPED is not a failure; empty is UNKNOWN."""
    assert endpoint.combine_statuses({"G1": "PASS", "G3": "FAIL"}) == "REJECT"
    assert endpoint.combine_statuses({"G1": "PASS", "G3": "UNMEASURABLE"}) == "REVIEW"
    assert endpoint.combine_statuses({"G1": "PASS", "G4": "SKIPPED"}) == "ACCEPT"
    assert endpoint.combine_statuses({}) == "UNKNOWN"


# --------------------------------------------------------------------------------------
# The two columns
# --------------------------------------------------------------------------------------


def test_scored_surface_relaxes_only_endpoint_only_families(
    run_tree: Path, audit_path: Path
) -> None:
    """G2 stops deciding for O-24 (first_and_final) and keeps deciding for O-32."""
    report = endpoint.build_report(run_tree, audit_path, bootstrap=0)
    clips = clips_by_key(report)

    relaxed = clips["O-24/endpoint/seed_20260828"]
    assert relaxed["strict_verdict"] == "REJECT"
    assert relaxed["scored_surface_verdict"] == "ACCEPT"
    assert relaxed["relaxation_applied"] is True
    assert relaxed["metadata_gates"] == ["G2"]
    assert relaxed["metadata_gate_statuses"] == {"G2": "FAIL"}
    assert relaxed["scored_gates"] == ["G1", "G3"]
    assert relaxed["frame_class"] == "first_and_final"

    kept = clips["O-32__physics_ramp/endpoint/seed_20260828"]
    assert kept["strict_verdict"] == kept["scored_surface_verdict"] == "REJECT"
    assert kept["relaxation_applied"] is False
    assert kept["metadata_gates"] == []
    assert kept["frame_class"] == "all_frames"


def test_a_readout_failure_is_never_relaxed_away(run_tree: Path, audit_path: Path) -> None:
    """G3 is always scored: an endpoint-only family still fails on a wrong final state."""
    clip = clips_by_key(endpoint.build_report(run_tree, audit_path, bootstrap=0))[
        "O-24/endpoint/seed_20260829"
    ]
    assert clip["strict_verdict"] == clip["scored_surface_verdict"] == "REJECT"
    assert clip["scored_first_failure"] == "G3"
    assert clip["relaxation_applied"] is True  # G2 was demoted; the verdict did not move


def test_strict_column_is_never_replaced(run_tree: Path, audit_path: Path) -> None:
    """Every row carries both verdicts, the frame class and the audit SHA."""
    report = endpoint.build_report(run_tree, audit_path, bootstrap=0)
    for clip in report["clips"]:
        assert "strict_verdict" in clip and "scored_surface_verdict" in clip
        assert "frame_class" in clip and "audit_source" in clip
    assert report["audit"]["sha256"] and len(report["audit"]["sha256"]) == 64
    assert report["audit"]["schema"] == endpoint.AUDIT_SCHEMA
    assert "never a substitute" in report["rules"]["never_replaces"]


def test_ungated_clip_is_unknown_not_a_rejection(run_tree: Path, audit_path: Path) -> None:
    """A generated-but-not-yet-judged clip is excluded from both rates."""
    report = endpoint.build_report(run_tree, audit_path, bootstrap=0)
    clip = clips_by_key(report)["O-15/endpoint/seed_20260828"]
    assert clip["gated"] is False
    assert clip["strict_verdict"] == clip["scored_surface_verdict"] == "UNKNOWN"
    arm = report["families"]["O-15"]["arms"]["endpoint"]
    assert arm["n_dirs"] == 1 and arm["n_gated"] == 0
    assert arm["strict_rate"] is None and arm["scored_surface_rate"] is None
    assert report["summary"]["n_seed_dirs"] == 5
    assert report["summary"]["n_gated"] == 4


def test_family_and_run_summaries_report_both_rules(run_tree: Path, audit_path: Path) -> None:
    """Per-arm and run-level counts exist for both columns and name what changed."""
    report = endpoint.build_report(run_tree, audit_path, bootstrap=0)
    arm = report["families"]["O-24"]["arms"]["endpoint"]
    assert arm["strict_accepted"] == 0
    assert arm["scored_surface_accepted"] == 1
    assert arm["verdicts_changed"] == ["O-24/endpoint/seed_20260828"]
    assert arm["strict_failures_by_gate"] == {"G2": 1, "G3": 1}
    assert arm["scored_failures_by_gate"] == {"G3": 1}
    summary = report["summary"]
    assert summary["strict_accepted"] == 1
    assert summary["scored_surface_accepted"] == 2
    assert summary["verdict_changes"] == ["O-24/endpoint/seed_20260828"]
    assert summary["endpoint_only_families"] == ["O-24"]
    assert summary["non_endpoint_families"] == ["O-15", "O-32"]


def test_headline_says_when_no_family_is_endpoint_only(tmp_path: Path) -> None:
    """The real run's case: every family reads mid-clip, so the columns agree by construction."""
    run = tmp_path / "endpoint-v1"
    write_seed(run, "O-32__physics_ramp", "endpoint", 1, {"G1": "PASS", "G2": "FAIL"})
    write_seed(run, "O-24", "endpoint", 1, {"G1": "PASS", "G2": "FAIL"})
    audit = write_audit(
        tmp_path / "audit.json",
        [audit_row("O-32", "all_frames"), audit_row("O-24", "sampled_frames")],
    )
    report = endpoint.build_report(run, audit, bootstrap=0)
    assert report["summary"]["n_relaxed"] == 0
    assert report["summary"]["n_verdict_changes"] == 0
    assert "BY CONSTRUCTION" in report["summary"]["headline"]
    assert "O-32=all_frames" in report["summary"]["headline"]
    assert all(c["scored_surface_verdict"] == c["strict_verdict"] for c in report["clips"])


def test_verdict_recompute_mismatch_is_surfaced(tmp_path: Path) -> None:
    """A gate file whose top-level verdict disagrees with its statuses is flagged, not hidden."""
    run = tmp_path / "endpoint-v1"
    write_seed(run, "O-24", "endpoint", 1, {"G1": "PASS", "G3": "FAIL"}, verdict="ACCEPT")
    audit = write_audit(tmp_path / "audit.json", [audit_row("O-24", "first_and_final")])
    clip = clips_by_key(endpoint.build_report(run, audit, bootstrap=0))["O-24/endpoint/seed_1"]
    assert clip["strict_verdict"] == "ACCEPT"
    assert clip["strict_verdict_recomputed"] == "REJECT"
    assert clip["verdict_recompute_mismatch"] is True


# --------------------------------------------------------------------------------------
# Degrading without the audit
# --------------------------------------------------------------------------------------


def test_missing_audit_degrades_to_strict_only(run_tree: Path, tmp_path: Path) -> None:
    """No audit on disk: both columns are the strict verdict and every row says why."""
    report = endpoint.build_report(run_tree, tmp_path / "absent.json", bootstrap=0)
    assert report["audit"]["present"] is False
    assert "not found" in report["audit"]["unavailable_reason"]
    assert report["summary"]["audit_unavailable"] is True
    assert "AUDIT UNAVAILABLE" in report["summary"]["headline"]
    assert report["summary"]["n_relaxed"] == 0
    for clip in report["clips"]:
        assert clip["audit_source"] == "audit_unavailable"
        assert clip["strict_verdict"] == clip["scored_surface_verdict"]
        assert clip["frame_class"] is None
        assert any("audit_unavailable" in note for note in clip["notes"])
    assert endpoint.markdown_table(report)


def test_no_audit_flag_and_unreadable_audit(run_tree: Path, tmp_path: Path) -> None:
    """``--no-audit`` and a corrupt file take the same graceful path."""
    assert endpoint.build_report(run_tree, None, bootstrap=0)["audit"]["present"] is False
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    report = endpoint.build_report(run_tree, bad, bootstrap=0)
    assert report["audit"]["present"] is False
    assert "not readable JSON" in report["audit"]["unavailable_reason"]
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"schema": endpoint.AUDIT_SCHEMA, "families": []}))
    assert (
        "no families list"
        in endpoint.build_report(run_tree, empty, bootstrap=0)["audit"]["unavailable_reason"]
    )


def test_unexpected_schema_is_used_but_flagged(run_tree: Path, tmp_path: Path) -> None:
    """A future schema still parses under the v1 field names, loudly."""
    audit = write_audit(
        tmp_path / "audit.json", [audit_row("O-24", "first_and_final")], schema="something/v9"
    )
    report = endpoint.build_report(run_tree, audit, bootstrap=0)
    assert report["audit"]["present"] is True
    assert "expected" in report["audit"]["unavailable_reason"]


def test_family_absent_from_the_audit_is_not_relaxed(run_tree: Path, tmp_path: Path) -> None:
    """A family with no audit row keeps the strict rule and says so."""
    audit = write_audit(tmp_path / "audit.json", [audit_row("O-24", "first_and_final")])
    clip = clips_by_key(endpoint.build_report(run_tree, audit, bootstrap=0))[
        "O-32__physics_ramp/endpoint/seed_20260828"
    ]
    assert clip["audit_source"] == "family_not_in_audit"
    assert clip["relaxation_applied"] is False
    assert clip["strict_verdict"] == clip["scored_surface_verdict"] == "REJECT"


def test_variant_key_resolves_to_its_bench_family(run_tree: Path, tmp_path: Path) -> None:
    """``O-32__physics_ramp`` is judged by the ``O-32`` evaluator row."""
    audit = write_audit(tmp_path / "audit.json", [audit_row("O-32", "final_frame_only")])
    clip = clips_by_key(endpoint.build_report(run_tree, audit, bootstrap=0))[
        "O-32__physics_ramp/endpoint/seed_20260828"
    ]
    assert clip["audit_source"] == "audit"
    assert clip["frame_class"] == "final_frame_only"
    assert clip["scored_surface_verdict"] == "ACCEPT"


# --------------------------------------------------------------------------------------
# pass@k
# --------------------------------------------------------------------------------------


def test_passk_is_computed_under_both_rules(run_tree: Path, audit_path: Path) -> None:
    """The unbiased estimator runs over the endpoint arms for each column."""
    report = endpoint.build_report(run_tree, audit_path, bootstrap=64, bootstrap_seed=7)
    strict = report["passk"]["strict"]
    scored = report["passk"]["scored_surface"]
    assert strict["rule"] == "strict" and scored["rule"] == "scored_surface"
    assert strict["n_gated_seeds"] == scored["n_gated_seeds"] == 4
    # O-24/endpoint: 0 of 2 strict, 1 of 2 on the scored surface.
    assert strict["families"]["O-24"]["endpoint"]["accepted"] == 0
    assert scored["families"]["O-24"]["endpoint"]["accepted"] == 1
    assert scored["families"]["O-24"]["endpoint"]["pass_at_k"][-1] == pytest.approx(1.0)
    assert "endpoint" in strict["aggregate"] and "endpoint_cause" in strict["aggregate"]
    assert endpoint.markdown_table(report)


def test_passk_reuses_the_unbiased_estimator(run_tree: Path, audit_path: Path) -> None:
    """pass@k values agree with report_passk.pass_at_k on the same (n, c)."""
    import report_passk as passk

    report = endpoint.build_report(run_tree, audit_path, bootstrap=0)
    row = report["passk"]["scored_surface"]["families"]["O-24"]["endpoint"]
    n, c = row["n_gated"], row["accepted"]
    assert row["pass_at_k"] == [pytest.approx(passk.pass_at_k(n, c, k)) for k in row["k"]]


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------


def test_cli_writes_the_report(run_tree: Path, audit_path: Path, tmp_path: Path) -> None:
    """``main`` writes the JSON where asked and prints the table."""
    out = tmp_path / "report.json"
    code = endpoint.main(
        [
            "--run-root",
            str(run_tree),
            "--audit",
            str(audit_path),
            "--out",
            str(out),
            "--bootstrap",
            "0",
            "--source-commit",
            "deadbeef",
        ]
    )
    assert code == 0
    payload = json.loads(out.read_text())
    assert payload["schema"] == "ccnf-endpoint-report/v1"
    assert payload["source_commit"] == "deadbeef"
    assert payload["run"] == "endpoint-v1"


def test_cli_no_audit_flag(run_tree: Path, audit_path: Path, tmp_path: Path) -> None:
    """``--no-audit`` ignores an audit that is present."""
    out = tmp_path / "report.json"
    endpoint.main(
        [
            "--run-root",
            str(run_tree),
            "--audit",
            str(audit_path),
            "--no-audit",
            "--out",
            str(out),
            "--bootstrap",
            "0",
        ]
    )
    assert json.loads(out.read_text())["audit"]["present"] is False


def test_markdown_shows_both_columns(run_tree: Path, audit_path: Path) -> None:
    """The table a human reads carries both verdicts and the audit provenance."""
    table = endpoint.markdown_table(endpoint.build_report(run_tree, audit_path, bootstrap=0))
    assert "strict ACCEPT" in table and "scored-surface ACCEPT" in table
    assert "first_and_final" in table and "all_frames" in table
    assert "sha256" in table
    assert "**NO**" in table  # the one clip whose verdicts disagree is marked


# --------------------------------------------------------------------------------------
# The run manifest
# --------------------------------------------------------------------------------------


@pytest.fixture()
def manifest() -> dict[str, Any]:
    """The parsed endpoint job manifest."""
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(MANIFEST.read_text())


def test_manifest_is_an_indexed_three_completion_job(manifest: dict[str, Any]) -> None:
    """One pod per staging, and the job name fits the 63-character limit."""
    assert manifest["kind"] == "Job"
    assert manifest["metadata"]["namespace"] == "svcl-self-improve"
    assert len(manifest["metadata"]["name"]) <= 63
    assert manifest["spec"]["completionMode"] == "Indexed"
    assert manifest["spec"]["completions"] == 3
    assert manifest["spec"]["parallelism"] == 3


def test_manifest_pod_spec_obeys_cluster_policy(manifest: dict[str, Any]) -> None:
    """Checked on the PARSED spec, so a mention in a comment cannot pass or fail it."""
    spec = manifest["spec"]["template"]["spec"]
    assert "tolerations" not in spec
    assert "priorityClassName" not in spec
    assert "nodeSelector" not in spec
    terms = spec["affinity"]["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][
        "nodeSelectorTerms"
    ]
    expr = terms[0]["matchExpressions"][0]
    assert expr["key"] == "nvidia.com/gpu.product"
    assert "NVIDIA-A10" in expr["values"]
    assert not any(v.startswith(("NVIDIA-A100", "NVIDIA-H100")) for v in expr["values"])
    container = spec["containers"][0]
    for block in ("limits", "requests"):
        assert container["resources"][block]["nvidia.com/gpu"] == "1"
        assert container["resources"][block]["memory"] == "120Gi"
        assert container["resources"][block]["cpu"] == "2"
    assert {v["name"] for v in spec["volumes"]} == {"outputs", "dev-shm"}
    pvc = next(v for v in spec["volumes"] if v["name"] == "outputs")
    assert pvc["persistentVolumeClaim"]["claimName"] == "think-gen-outputs-pvc"


def test_manifest_run_configuration(manifest: dict[str, Any]) -> None:
    """Arms, seeds, seed base, run name and the VRAM reserve are the pre-registered ones."""
    env = {
        e["name"]: e.get("value")
        for e in manifest["spec"]["template"]["spec"]["containers"][0]["env"]
    }
    assert env["RUN_NAME"] == "endpoint-v1"
    assert env["ARMS"] == ",".join(endpoint.ENDPOINT_ARMS)
    assert env["NUM_SEEDS_ENDPOINT"] == "3"
    assert env["NUM_SEEDS_ENDPOINT_CAUSE"] == "3"
    assert env["SEED_BASE"] == "20260828"
    assert env["VRAM_RESERVE_GB"] == "16"


def script(manifest: dict[str, Any]) -> str:
    """The container's shell script."""
    return manifest["spec"]["template"]["spec"]["containers"][0]["args"][0]


def test_manifest_script_contract(manifest: dict[str, Any]) -> None:
    """set -e / pipefail, the answer-frame precondition, the run dir and the sentinel."""
    body = script(manifest)
    assert "set -e" in body and "set -o pipefail" in body
    assert "answer_frame.png" in body
    assert "/outputs/natural-alt/runs/${RUN_NAME}" in body
    assert "CCNF_ENDPOINT_COMPLETE" in body
    assert "--vram-reserve-gb" in body
    # The other runs' output roots are never written.
    for other in ("runs/smoke-v1", "runs/restage-v1", "runs/calib-v1"):
        assert other not in body


def test_manifest_answer_frame_check_precedes_generation(manifest: dict[str, Any]) -> None:
    """The precondition is cheap and must fail before apt/pip and the model load."""
    body = script(manifest)
    assert body.index("answer_frame.png") < body.index("apt-get update")
    assert body.index("answer_frame.png") < body.index("=== generate")


def test_manifest_index_map_comes_from_the_registry(manifest: dict[str, Any]) -> None:
    """The map is read from ccnf_items at runtime; the fallback cannot drift from the report."""
    body = script(manifest)
    assert 'getattr(ccnf_items, "ENDPOINT_KEYS", None)' in body
    match = re.search(r"FALLBACK = \(([^)]*)\)", body)
    assert match is not None
    fallback = tuple(re.findall(r'"([^"]+)"', match.group(1)))
    assert fallback == endpoint.ENDPOINT_KEYS
    # Index order: the two families cause conditioning could not land, then the control.
    assert endpoint.ENDPOINT_KEYS == ("O-32__physics_ramp", "O-15", "O-24")
    # And every key must exist in the registry the job validates against.
    for key in endpoint.ENDPOINT_KEYS:
        assert key in ccnf_items.ITEMS


def test_manifest_script_is_valid_bash(manifest: dict[str, Any], tmp_path: Path) -> None:
    """``bash -n`` over the block scalar, so a heredoc mistake is caught before a GPU is."""
    bash = shutil.which("bash")
    if bash is None:  # pragma: no cover -- bash is present on every machine we run on
        pytest.skip("bash not available")
    path = tmp_path / "args.sh"
    path.write_text(script(manifest))
    result = subprocess.run([bash, "-n", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


# --------------------------------------------------------------------------------------
# Drift against the frame classes measured when this module shipped
# --------------------------------------------------------------------------------------


def test_recorded_frame_classes_cover_the_run(tmp_path: Path) -> None:
    """Every staging of the run has a recorded frame class to compare a new audit against."""
    for key in endpoint.ENDPOINT_KEYS:
        assert endpoint.bench_family(key) in endpoint.RECORDED_FRAME_CLASSES
    # None of them is endpoint-only: the relaxation is a no-op for this run, by measurement.
    assert not any(
        cls in endpoint.ENDPOINT_FRAME_CLASSES for cls in endpoint.RECORDED_FRAME_CLASSES.values()
    )


def test_frame_class_drift_is_reported(tmp_path: Path) -> None:
    """An audit that reclassifies a family is flagged in the JSON and in the table."""
    run = tmp_path / "endpoint-v1"
    write_seed(run, "O-32__physics_ramp", "endpoint", 1, {"G1": "PASS", "G2": "FAIL"})
    audit = write_audit(tmp_path / "audit.json", [audit_row("O-32", "final_frame_only")])
    report = endpoint.build_report(run, audit, bootstrap=0)
    assert report["audit"]["frame_class_drift"] == [
        {"family": "O-32", "recorded": "all_frames", "measured": "final_frame_only"}
    ]
    assert report["audit"]["sha256_matches_recorded"] is False
    assert "FRAME CLASS MOVED" in endpoint.markdown_table(report)


def test_no_drift_when_the_audit_agrees(run_tree: Path, tmp_path: Path) -> None:
    """The recorded classes reproduce: no drift row, no warning in the table."""
    audit = write_audit(
        tmp_path / "audit.json",
        [audit_row(f, c) for f, c in endpoint.RECORDED_FRAME_CLASSES.items()],
    )
    report = endpoint.build_report(run_tree, audit, bootstrap=0)
    assert report["audit"]["frame_class_drift"] == []
    assert "FRAME CLASS MOVED" not in endpoint.markdown_table(report)
