"""Publish transparent audit corrections and matched-family method tables.

This is a local postprocessor. It makes no API calls and never changes primary results.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from think_gen.omni_ranking.scoring import (
    DIMENSIONS,
    aggregate,
    matched_comparisons,
    transfer_index,
)

LABELS = {
    "natural_frame_abstract_video": "Natural reference image + abstract video",
    "abstract_frame_abstract_video": "Abstract reference image + abstract video",
    "composited_video_polish": "Composited natural video + Omni polish",
    "natural_frame_rendered_video": "Natural reference image + rendered video",
    "rendered_video_only": "Rendered video only",
    "second_pass_natural_subject": "Second-pass natural selector replacement",
    "video_with_endpoints": "Video + endpoint image conditioning",
    "abstract_video_only": "Abstract video only",
    "multiple_keyframes": "Multiple keyframes",
    "altered_guide": "Altered motion guide",
    "natural_endpoints_only": "Natural endpoint images only",
}
CORE = {"G-12", "O-15", "O-17", "O-18", "O-39"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply_audits(results: list[dict], audits: list[dict], run: Path) -> list[dict]:
    """Reject stale audits and retain every original score alongside corrections."""
    by_id = {r["id"]: r for r in results}
    if len(by_id) != len(results):
        raise ValueError("Duplicate result ID")
    audit_map = {}
    for audit in audits:
        identifier = audit["id"]
        if identifier in audit_map:
            raise ValueError("Duplicate audit ID")
        if identifier not in by_id:
            raise ValueError(f"Audit has no completed result: {identifier}")
        if by_id[identifier]["sha256"] != audit["candidate_sha256"]:
            raise ValueError("Audit candidate hash mismatch")
        for dimension, score in audit["score_overrides"].items():
            if dimension not in DIMENSIONS or type(score) is not int or score not in range(1, 6):
                raise ValueError("Invalid audit score override")
        if not audit.get("reason") or not audit.get("evidence"):
            raise ValueError("Audit requires a reason and evidence")
        if any(not (run / p).is_file() for p in audit["evidence"]):
            raise ValueError("Missing audit evidence")
        audit_map[identifier] = audit
    output = copy.deepcopy(results)
    for result in output:
        if "raw_scores" in result:
            result["model_scores_before_numeric_veto"] = copy.deepcopy(result["raw_scores"])
        result["raw_scores"] = copy.deepcopy(result["scores"])
        result["raw_index"] = result["index"]
        result["assistant_audit"] = audit_map.get(result["id"])
        if result["assistant_audit"]:
            result["scores"].update(result["assistant_audit"]["score_overrides"])
        result["index"] = transfer_index(result["scores"])
        result["all_dimensions_at_least_four"] = all(
            result["scores"].get(d, 0) >= 4 for d in DIMENSIONS
        )
    return output


def canonical_recipes(results: list[dict]) -> tuple[list[dict], list[dict]]:
    """Attribute repeated configurations to their earliest recorded recipe label."""
    groups = defaultdict(list)
    output = copy.deepcopy(results)
    for result in output:
        groups[result["configuration_group"]].append(result)
    aliases = []
    for configuration, members in groups.items():
        original_labels = sorted({r["recipe"] for r in members})
        earliest = min(members, key=lambda r: (r.get("timestamp") or "9999", r["id"]))
        if len(original_labels) > 1:
            aliases.append(
                {
                    "configuration_group": configuration,
                    "canonical_recipe": earliest["recipe"],
                    "recorded_labels": original_labels,
                    "ids": sorted(r["id"] for r in members),
                }
            )
        for member in members:
            member["canonical_recipe"] = earliest["recipe"]
    return output, aliases


def table(rows: list[dict]) -> list[str]:
    header = (
        "| Method | Index /100 | Clips | Configs | Families | D | I | F | T | C | All five ≥4 |"
    )
    lines = [header, "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        index = row["index"]
        scores = " | ".join(f"{row['scores'][d]:.2f}" for d in DIMENSIONS)
        value = "unresolved" if index is None else f"{index:.2f}"
        lines.append(
            f"| {LABELS.get(row['method'], row['method'])} | {value} | {row['videos']} | "
            f"{row['configurations']} | {len(row['families'])} | {scores} | "
            f"{row['joint_high_ratings']} |"
        )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    run = args.run.resolve()
    manifest = json.loads((run / "manifest.json").read_text())
    raw = json.loads((run / "results.json").read_text())
    expected = {r["id"] for r in manifest["items"]}
    if len(expected) != len(manifest["items"]) or {r["id"] for r in raw} != expected:
        raise SystemExit("Refusing final report: inventory and completed results differ")
    if any(r.get("errors") for r in raw):
        raise SystemExit("Refusing final report: unresolved evaluation errors")
    audits = json.loads((run / "assistant-audits.json").read_text())["items"]
    corrected = apply_audits(raw, audits, run)
    corrected, aliases = canonical_recipes(corrected)
    pipelines = aggregate(corrected, "pipeline")
    recipes = aggregate(corrected, "canonical_recipe")
    core_results = [r for r in corrected if r["family"] in CORE]
    core_rows = [r for r in aggregate(core_results, "pipeline") if CORE <= set(r["families"])]
    diagnostics = json.loads((run / "trajectory-diagnostics-v2/summary.json").read_text())
    full = [
        r for r in corrected if r["scope"] == "full_sequence" and r["kind"] == "original_generation"
    ]
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete_provisional_ranking_not_release_certification",
        "evaluated_videos": len(corrected),
        "full_sequence_originals": len(full),
        "unscorable_ids": [r["id"] for r in corrected if r["index"] is None],
        "raw_joint_high_ratings_full_sequence": sum(
            r["all_dimensions_at_least_four"]
            for r in raw
            if r["scope"] == "full_sequence" and r["kind"] == "original_generation"
        ),
        "audited_joint_high_ratings_full_sequence": sum(
            r["all_dimensions_at_least_four"] for r in full
        ),
        "audited_videos": len(audits),
        "videos_with_score_corrections": sum(bool(a["score_overrides"]) for a in audits),
        "independent_human_validation": False,
        "pipeline_ranking": pipelines,
        "core_five_family_ranking": core_rows,
        "recipe_ranking": recipes,
        "recipe_configuration_aliases": aliases,
        "matched_family_comparisons": matched_comparisons(pipelines),
        "raw_pipeline_ranking": aggregate(raw, "pipeline"),
        "trajectory_measurements": {
            "attempted": len(diagnostics),
            "measured": sum(
                r["measurement"]["status"] == "measured_under_assumptions" for r in diagnostics
            ),
            "changes_to_primary_scores": False,
        },
        "input_hashes": {
            name: digest(run / name)
            for name in [
                "manifest.json",
                "results.json",
                "assistant-audits.json",
                "run.json",
                "trajectory-diagnostics-v2/summary.json",
            ]
        },
        "postprocessor_sha256": digest(Path(__file__)),
    }
    (run / "audited-results.json").write_text(json.dumps(corrected, indent=2) + "\n")
    (run / "audited-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    fields = [
        "id",
        "family",
        "pipeline",
        "recipe",
        "canonical_recipe",
        "scope",
        "kind",
        "model",
        "seed",
        "configuration_group",
        "index",
        "raw_index",
        *DIMENSIONS,
        "all_dimensions_at_least_four",
        "audit_reason",
        "video",
        "reference",
        "evidence",
    ]
    with (run / "audited-results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for result in corrected:
            row = {k: result.get(k) for k in fields}
            row.update(result["scores"])
            row["audit_reason"] = (result["assistant_audit"] or {}).get("reason", "")
            row["evidence"] = str(run / "items" / result["id"] / "evidence/aligned-reference.png")
            writer.writerow(row)
    lines = [
        "# Omni method ranking — completed archive, with disclosed assistant audits",
        "",
        f"{len(corrected)} videos scored; {len(full)} full-sequence original generations ranked. "
        "Partial motion probes and local corrected derivatives are listed separately below.",
        "",
        "D=domain appearance, I=initial state, F=final state, T=trajectory, C=coherence; each 1–5. "
        "Index = 100 × (D−1)/4 × (min(I,F,T,C)−1)/4. It is an ordinal operating index, "
        "not a probability or calibrated pass rate. Scores of 4 throughout give 56.25, not 100.",
        "",
        "Every saved generation is retained. Average repeats within exact request configuration, "
        "then configurations within family, then families equally. Different families/tasks, "
        "prompts and generator versions confound causal comparisons. These are archive rankings.",
        "",
        f"{len(audits)} assistant spot audits; "
        f"{summary['videos_with_score_corrections']} have explicit score corrections. "
        "These are not independent human validation. Raw results remain unchanged.",
        "",
        "## Methods tested on at least three families",
        "",
        *table([r for r in pipelines if len(r["families"]) >= 3]),
        "",
        "## Matched comparison on the original five families",
        "",
        "G-12, O-15, O-17, O-18, O-39 only; every displayed method covers all five. "
        "Counts and all dimension means in this table are restricted to those families.",
        "",
        *table(core_rows),
        "",
        "## Narrower experiments",
        "",
        *table([r for r in pipelines if len(r["families"]) < 3]),
        "",
        "## Prompt/conditioning recipes",
        "",
        "Repeated configurations recorded under different run labels are assigned to their "
        "earliest recipe label. Exact aliases are listed in audited-summary.json. "
        "A recipe tried on one family is not a general winner.",
        "",
        *table(recipes),
        "",
        "## Separate partial probes and local derivatives",
        "",
        "| Video | Family | Scope | Kind | Index |",
        "|---|---|---|---|---:|",
    ]
    for result in corrected:
        if result not in full:
            lines.append(
                f"| [{result['id']}]({result['video']}) | {result['family']} | "
                f"{result['scope']} | {result['kind']} | {result['index']} |"
            )
    lines += ["", "## Assistant audit evidence", ""]
    for audit in audits:
        evidence = audit["evidence"][0]
        lines += [
            f"- [{audit['id']}]({evidence}): {audit['reason']} "
            f"Overrides: `{json.dumps(audit['score_overrides'])}`."
        ]
    lines += [
        "",
        "## Reproduction and limits",
        "",
        "Pinned prompts, source hashes, generator provenance and code snapshot are in "
        "run.json and implementation/. Raw two-pass judgments and timestamps are "
        "in results.json and items/*/api/. Full decoded evidence is retained per clip.",
        "",
        "Trajectory diagnostics are supplementary and do not silently alter scores. "
        "Unique-color tracking succeeds only for a subset of G-22/O-32/O-62; unsupported "
        "detections stay unresolved. Distances use native scene width and monotone ordered "
        "curve matching. Camera motion/identity need visual audit. Polyline interpolation "
        "does not prove continuity; maximum inter-frame steps are also recorded.",
        "",
        "Same route and event order are required; playback-speed and hold differences are "
        "allowed. Natural object counterparts are permitted by role; task-relevant colors "
        "and counts remain constraints. This is not pixel identity or physical validation.",
        "",
    ]
    (run / "audited-report.md").write_text("\n".join(lines))
    (run / "postprocessor.py").write_bytes(Path(__file__).read_bytes())
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "evaluated_videos",
                    "full_sequence_originals",
                    "unscorable_ids",
                    "audited_videos",
                    "videos_with_score_corrections",
                ]
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
