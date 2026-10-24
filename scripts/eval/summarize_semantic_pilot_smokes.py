#!/usr/bin/env python3
"""Summarize unqualified CPU semantic smokes without treating controls as gold labels."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    annotations = {r["record_id"]: r for r in json.loads(args.annotations.read_text())["records"]}
    cases, summaries, hashes, versions = [], [], {}, []
    for domain in ("blender", "photoreal"):
        for kind in ("self", "frozen", "truncated"):
            name = f"{domain}-{kind}"
            path = args.runs / name / "results.json"
            result = json.loads(path.read_text())
            assert result["n_inventory"] == 500 and result["n_annotated"] == 25
            assert result["mean_score"] is None and not result["semantic_validated"]
            assert result["inputs"]["annotation_sha256"] == digest(args.annotations)
            hashes[name] = {"path": str(path.resolve()), "sha256": digest(path)}
            versions.append(result["source_sha256"])
            family_rows = defaultdict(list)
            for row in result["samples"]:
                assert row["score"] is None and not row["semantic_validated"]
                if row["record_id"] not in annotations:
                    assert row["status"] == "scorer_unsupported"
                    continue
                family_rows[row["family"]].append(row)
                annotation = annotations[row["record_id"]]
                cases.append(
                    {
                        "case_id": name + "/" + row["record_id"],
                        "record_id": row["record_id"],
                        "paired_item_id": row["paired_item_id"],
                        "family": row["family"],
                        "domain": domain,
                        "control": kind,
                        "phase": annotation["phase"],
                        "status": row["status"],
                        "video_sha256": row.get("video_sha256"),
                        "prompt_sha256": annotation["prompt_sha256"],
                        "annotation_sha256": row["annotation_sha256"],
                        "candidate_satisfied": row["candidate_satisfied"],
                        "evidence_path": row.get("evidence_path"),
                        "human_label": None,
                    }
                )
            for family, rows in sorted(family_rows.items()):
                assert len(rows) == 5
                summaries.append(
                    {
                        "domain": domain,
                        "control": kind,
                        "family": family,
                        "attempts": len(rows),
                        "candidate_satisfied": sum(r["candidate_satisfied"] is True for r in rows),
                        "candidate_not_satisfied": sum(
                            r["candidate_satisfied"] is False for r in rows
                        ),
                        "unmeasurable": sum(r["status"] == "unmeasurable" for r in rows),
                        "instrument_errors": sum(
                            r["status"] not in {"measured", "unmeasurable"} for r in rows
                        ),
                    }
                )
    assert len(cases) == 150 and len({c["case_id"] for c in cases}) == 150
    assert all(v == versions[0] for v in versions)
    report = {
        "schema_version": "vbvr-semantic-smoke-summary/1",
        "n_attempts": len(cases),
        "n_paired_source_items": len({c["paired_item_id"] for c in cases}),
        "n_domain_references": len(annotations),
        "inventory_rows_per_run": 500,
        "unsupported_rows_per_run": 475,
        "status_counts": dict(Counter(c["status"] for c in cases)),
        "semantic_validated": False,
        "official_mean_score": None,
        "human_labeled_cases": 0,
        "phase": "development_exposed",
        "annotation_file_sha256": digest(args.annotations),
        "source_sha256": versions[0],
        "run_receipts": hashes,
        "family_domain_control": summaries,
        "limits": [
            "Candidate outcomes are not accuracy; references and controls are not gold labels.",
            "All source items were available during development; none is fresh heldout evidence.",
            "Controls and domain twins are related; 150 cases are not 150 independent samples.",
            "Human reference/perception labels, fresh heldout controls and G3 remain pending.",
        ],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    for name, value in (("smoke-results.json", report), ("screen-cases.json", cases)):
        (args.out / name).write_text(json.dumps(value, indent=2) + "\n")
    with (args.out / "smoke-results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summaries[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(summaries)
    print(
        json.dumps({k: report[k] for k in ("n_attempts", "n_paired_source_items", "status_counts")})
    )


if __name__ == "__main__":
    main()
