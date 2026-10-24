#!/usr/bin/env python3
"""Freeze diagnostic eligibility and prepare domain-native semantic annotation records."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ANALYSIS = ROOT / "docs/analysis/evalkit-natural-2026-10-23"
IMPORTS = ROOT / "outputs/evalkit-natural-adaptation-20261023/manifests"
PILOTS = {
    "G-131": (
        "selection",
        [
            "identify the continuation relation from the source sequence",
            "map every candidate to a domain-native object ID",
            "mark exactly the valid continuation; preserve all candidates",
        ],
    ),
    "O-39": (
        "route",
        [
            "map agent, start, goal, walls and legal adjacency",
            "reach goal by a legal shortest route; allow alternative shortest routes",
            "preserve maze and agent identity",
        ],
    ),
    "O-15": (
        "bounce",
        [
            "annotate ball centre, wall contacts and timestamps",
            "apply only initial-direction conditions present in the exact prompt",
            "verify continuous travel and legal reflections; abstain on lost tracks",
        ],
    ),
    "O-58": (
        "count_state",
        [
            "map initial object order and deletion targets",
            "check exact prompt operation, including any retained fade clause",
            "preserve every non-target identity and required position",
        ],
    ),
    "O-31": (
        "physical_attributes",
        [
            "annotate subject, initial and final calibrated dimensions",
            "check the exact numeric/relative size predicate from the prompt",
            "separate perspective/camera change from object size change",
        ],
    ),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    review_path = ANALYSIS / "prompt-review/review.json"
    review = json.loads(review_path.read_text())["families"]
    records, families, sources = [], {}, {}
    for name in ("blender-r1", "photoreal-r15"):
        path = IMPORTS / name / "manifest.json"
        manifest = json.loads(path.read_text())
        sources[name] = {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}
        for item in manifest["records"]:
            family, domain, sample = (item[k] for k in ("family", "domain", "sample"))
            finding = review[family]["items"][f"{sample}/{domain}"]
            assert finding["current_prompt"] == item["prompt_text"]
            group, predicates = PILOTS.get(family, ("pending_family_specification", []))
            families[family] = {
                "family": family,
                "pilot_group": group,
                "predicate_requirements": predicates,
                "spec_status": "draft_pending_domain_native_annotation_and_owner_review",
                "scorer_support": "diagnostic_only",
                "semantic_qualified": False,
            }
            records.append(
                {
                    "record_id": item["record_id"],
                    "paired_item_id": item["paired_item_id"],
                    "family": family,
                    "domain": domain,
                    "sample": sample,
                    "prompt_revision": item["prompt_revision"],
                    "prompt_text": item["prompt_text"],
                    "prompt_sha256": item["prompt_sha256"],
                    "first_frame_sha256": item["first_frame"]["sha256"],
                    "reference_video_sha256": item["video"]["sha256"],
                    "diagnostic_eligible": True,
                    "semantic_eligible": False,
                    "problem_validity": "requires_independent_adjudication",
                    "reference_validity": "flagged_issue"
                    if finding["final"] == "STAGING_ISSUE"
                    else "requires_independent_adjudication",
                    "pair_equivalence": item["pair_equivalence"],
                    "prompt_review_verdict": finding["final"],
                    "prompt_review_reason": finding.get("skeptic", finding["reviewer"]).get(
                        "reason"
                    ),
                    "release_issues": item["issues"],
                    "release_flags": item["flags"],
                    "pilot_group": group,
                    "partition": "calibration" if int(sample) < 3 else "held_out_test",
                    "domain_native_objects": None,
                    "answer_predicate_parameters": None,
                    "domain_native_geometry": None,
                    "evidence_frames": [],
                    "human_labels": [],
                    "adjudicator": None,
                    "source_state_provenance": item["state"] if domain == "blender" else None,
                    "source_state_mapping_validated": False,
                }
            )
    assert len(records) == 1000 and len(families) == 100
    out = ANALYSIS / "semantic-contracts-candidate.json"
    data = {
        "schema_version": "vbvr-semantic-contract-candidate/1",
        "status": "diagnostic_inventory_frozen_semantic_contracts_pending",
        "release_changed": False,
        "sources": sources,
        "review_sha256": digest(review_path),
        "eligibility_policy": "all_500_per_domain_diagnostic_none_semantically_qualified",
        "split_policy": "matched twins share partition; samples 0-2 calibration, 3-4 test; "
        "this is within-family pilot evaluation, not unseen-family generalization",
        "families": list(families.values()),
        "records": records,
    }
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(records)} contracts / {len(families)} families; human labels: 0; {out}")


if __name__ == "__main__":
    main()
