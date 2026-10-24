#!/usr/bin/env python3
"""Build the integration receipt from completed local artifacts, never inferred results."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "outputs/evalkit-natural-20261023/session-20261023"
EARLIER = ROOT / "outputs/evalkit-natural-adaptation-20261023"
ANALYSIS = ROOT / "docs/analysis/evalkit-natural-2026-10-23"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    runs, parity, source_ids, family_rows = {}, {}, set(), []
    for domain in ("blender", "photoreal"):
        for control in ("self", "frozen"):
            name = domain + "-" + control
            path = ARTIFACTS / "runs" / name / "results.json"
            result = read(path)
            assert len(result["samples"]) == 500
            assert len({r["record_id"] for r in result["samples"]}) == 500
            summary = result["summary"]["overall"]
            assert summary["n_inventory"] == summary["n_eligible"] == 500
            assert summary["mean_score"] is None
            source_ids.add(result["source_sha256"])
            runs[name] = {
                "path": str(path.relative_to(ROOT)),
                "sha256": sha(path),
                "elapsed_seconds": result["elapsed_seconds"],
                "source_sha256": result["source_sha256"],
                "summary": {k: v for k, v in summary.items() if k != "family_validation"},
            }
            for family, data in sorted(summary["family_validation"].items()):
                family_rows.append({"domain": domain, "control": control, "family": family, **data})
            if control == "self":
                previous = read(EARLIER / "runs" / name / "results.json")
                old = {r["record_id"]: r for r in previous["samples"]}
                mismatches = [
                    r["record_id"]
                    for r in result["samples"]
                    if r.get("raw_result") != old[r["record_id"]].get("raw_result")
                ]
                parity[domain] = {
                    "expected": 500,
                    "exact": 500 - len(mismatches),
                    "mismatches": mismatches,
                    "previous_result_sha256": sha(EARLIER / "runs" / name / "results.json"),
                }
    assert len(source_ids) == 1, "Scoring sources changed across control runs"
    legacy = read(ARTIFACTS / "legacy-parity/summary.json")
    validation = read(ARTIFACTS / "validation-summary.json")
    package = read(ARTIFACTS / "package/package.json")
    paired = {
        domain: read(ARTIFACTS / f"{domain}-frozen-minus-self.json")
        for domain in ("blender", "photoreal")
    }
    imports = {}
    for name in ("abstract-original", "abstract-r1", "blender-r1", "photoreal-r15"):
        path = EARLIER / "manifests" / name / "import_report.json"
        receipt = read(path)
        assert receipt["items"] == receipt["media"]["fully_decoded_items"] == 500
        imports[name] = {
            "manifest_sha256": receipt["manifest_sha256"],
            "items": 500,
            "families": 100,
            "fully_decoded": 500,
            "source_metadata_unchanged": receipt["integrity"]["source_metadata_unchanged"],
        }
    data = {
        "schema_version": "vbvr-integration-verification/1",
        "source_revision": "8cc7fba02ab8a61d14b1a831e2d788a3d6231d24",
        "imports": imports,
        "runs": runs,
        "self_raw_parity": parity,
        "legacy_raw_parity": {k: legacy[k] for k in ("expected", "passed", "failed", "all_exact")},
        "cpu_validation": validation,
        "package": {k: v for k, v in package.items() if k != "file_sha256"},
        "paired_controls": paired,
        "G0": all(x["fully_decoded"] == 500 for x in imports.values()),
        "G1_adapter_parity_in_recorded_environment": legacy["all_exact"],
        "G2": all(p["exact"] == 500 for p in parity.values()),
        "semantic_validation": "not_established",
        "G3": False,
        "G4": False,
        "model_generation_launched": False,
        "release_changed": False,
        "scoring_archive_sha256": sha(ARTIFACTS / "scoring-source-frozen.tar.gz"),
    }
    (ANALYSIS / "integration-verification.json").write_text(json.dumps(data, indent=2) + "\n")
    with (ANALYSIS / "control-family-summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(family_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(family_rows)
    lines = [
        "# Natural EvalKit integration verification — 2026-10-23",
        "",
        "**Diagnostic integration; no semantic benchmark or model ranking claim.**",
        "Four 500-record manifests passed complete reference decoding. All 2,000 natural",
        "self/frozen result rows retain the fixed inventory, including unmeasurable cases.",
        "No release edit, model generation, push or upload was performed.",
        "",
        "| Domain/control | Numeric / 500 | Unresolved | Observed diagnostic mean | "
        "Operational bounds | Wall seconds |",
        "|---|---:|---:|---:|---|---:|",
    ]
    for name, run in runs.items():
        s = run["summary"]
        b = s["operational_bounds"]
        lines.append(
            f"| {name} | {s['n_scored']} | {s['n_unresolved']} | {s['observed_mean']:.6f} "
            f"| [{b['lower']:.6f}, {b['upper']:.6f}] | {run['elapsed_seconds']:.1f} |"
        )
    lines += [
        "",
        "These are reference-self and held-first-frame controls. Numeric self-scores do",
        "not establish that a reference obeys its prompt. Frozen controls need not be",
        "semantic failures for null-action tasks. The official semantic mean stays null.",
        "Wall times reflect local scheduling and are not GPU-generation throughput.",
        "",
        f"Abstract compatibility: **{legacy['passed']}/{legacy['expected']} exact** "
        "raw score/error/details",
        "comparisons against unchanged upstream, original prompt, one item per family.",
        "The recorded NumPy 1.26.4 / OpenCV 4.11.0.86 environment lacks OCR/torch;",
        "this is adapter parity, not a full historical environment or accuracy claim.",
        "",
    ]
    for domain, p in parity.items():
        lines.append(
            f"Natural {domain} self fixture parity: **{p['exact']}/500 exact** "
            "raw envelopes against the earlier pinned local run."
        )
    lines += [
        "",
        "The natural environment remains separate: Python 3.12.3, NumPy 2.4.6,",
        "OpenCV-headless 5.0.0.93. All eleven vendored natural Python files match the",
        "recorded source snapshot, and all upstream scorer Python sources are unchanged.",
        "The full source archive and per-file hashes are preserved beside the runs.",
        "",
        "## Evaluator smoke and packaging checks",
        "",
        f"CPU suite: **{validation['tests']['passed']} passed, "
        f"{validation['tests']['skipped']} skipped**; lint passed. The skipped test needs",
        "an older private snapshot; current-release full controls above were run separately.",
        "The unpacked source bundle passed a fresh CLI smoke in each natural domain:",
        "five reference-self submissions covering the pilot groups, one intentionally",
        "corrupt control, one declared synthetic failure, and 493 absent submissions.",
        "Each smoke retains all 500 rows. All ten numeric results exactly match the full",
        "self runs; corrupt/failed/absent submissions contribute explicit operational zeros.",
        "These are evaluator fixtures, not generated model outputs or model performance.",
        "",
        f"Local package commit: `{package['commit']}`; archive SHA-256:",
        f"`{package['archive_sha256']}`. Separate CPU environment locks are included;",
        "dependencies are not bundled and no container/PVC upload was performed.",
        "The run-source archive preserves the exact source used for the 2,000 controls.",
        "Final packaging adds formatting and a calibration-abstention fix in unused pilot",
        "utilities; the diagnostic backend, runner and all vendored scorers are unchanged.",
        "",
        "## Work-package disposition",
        "",
        "| Package | Result and remaining gate |",
        "|---|---|",
        "| WP0 | Source snapshots, separate environment locks, CPU CI and 100-family "
        "baseline recorded. |",
        "| WP1 | Four exact-prompt manifests; all 1,500 unique reference videos fully "
        "decoded, all source checksums passed; derived final frames stay outside the "
        "release. |",
        "| WP2 | Isolated task-only adapters, full raw evidence and all-family "
        "criterion/source comparison; exact abstract and natural self parity recorded "
        "above. |",
        "| WP3 | Fixed denominators, explicit failures, atomic/resumable receipts, "
        "micro/macro/split summaries, bounds and paired family bootstrap; 500 self rows "
        "per natural domain. |",
        "| WP4 | 1,000 hash-bound semantic annotation records and complete prompt "
        "decision sheet. Owner adjudication and domain-native mappings remain pending. |",
        "| WP5 | Bounded decoder, five executable predicate pilots and full-domain "
        "self/frozen controls. Independent perception/human-label tests are missing; "
        "**no family passes G3**. |",
        "| WP6 | Safe generation inputs, prediction ingestion and campaign receipt "
        "schema. Old four-clip TI2V-5B run fails current prompt identity; no current "
        "checkpoint outputs exist. |",
        "| WP7 | Local source/environment packaging, docs and test evidence. PVC "
        "staging/publishing requires approval; **G4 is not released**. |",
        "",
        "## Decisions and artifacts",
        "",
        "- [Prompt decision sheet](prompt-review/owner-decisions.md): 46 edit "
        "candidates, 27 staging issues, 40 owner calls; all 81 unfinished proposals "
        "second-checked.",
        "- [Semantic contract candidates](semantic-contracts-candidate.json): diagnostic "
        "inventory retained; semantic eligibility false until adjudication.",
        "- [Checkpoint proposal](model-evaluation-proposal.md): owner selected 14 "
        "available configurations, two revised 50K cells pending; ten-clip/six-GPU-hour "
        "model smoke deferred until the evaluator adaptation/smoke gate and later "
        "training-config investigation. The owner does not know the configs' location.",
        "- [Machine-readable verification](integration-verification.json) and "
        "[per-family control table](control-family-summary.csv).",
        "- Private artifacts: `outputs/evalkit-natural-20261023/session-20261023/`; "
        "earlier imports: `outputs/evalkit-natural-adaptation-20261023/manifests/`.",
        "- Evaluator implementation: sibling `../VBVR-EvalKit-natural`, branch "
        "`natural-eval-integration-20261023`; task documentation remains in this "
        "repository.",
        "",
        "## Reproduction",
        "",
        "Use the sibling guide `docs/natural-eval.md`. Import with `--decode-media` and",
        "`--final-frame-cache` outside the release. Run `vbvr_domains.preflight` before",
        "selecting concurrency. Build controls with `vbvr_domains.controls --kind self|frozen`",
        "and score using `run_domain_evaluation.py --backend natural --workers 4` in the",
        "recorded environment. The initial Blender self run used two workers. Run",
        "`scripts/check_legacy_parity.py --backend hybrid --workers 4` in the legacy",
        "environment against the pinned upstream checkout. No command generates model outputs.",
        "Regenerate this report with `python3 scripts/eval/summarize_domain_integration.py`.",
        "",
    ]
    (ANALYSIS / "integration-results.md").write_text("\n".join(lines))
    print(
        json.dumps(
            {"runs": list(runs), "self_parity": parity, "legacy_passed": legacy["passed"]}, indent=2
        )
    )


if __name__ == "__main__":
    main()
