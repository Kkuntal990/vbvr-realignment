"""Freeze the Omni scope and describe the existing scorer without semantic overclaims.

Run ``.venv/bin/python scripts/eval/omni_evalkit_contract.py`` to build the review
contract; ``--check`` checks the checked-in artifacts. This does not run an evaluator.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from think_gen.natural_evalkit.evaluators import evaluator_kind  # noqa: E402
from think_gen.natural_evalkit.specs import (  # noqa: E402
    COMPONENT_NAMES,
    FAMILY_SPECS,
    family_weights,
)

REVISION = "omni-evalkit-contract-r1"
DATASET_REPO = "xvreason/vbvr-natural-omni"
DATASET_COMMIT = "f88e419bd1f763c980519a41c96e182a948c5916"
PROMPT_SHA256 = "3eb75eaddbebe9b74880babc4be464825f937f4da7cb89d278fea95b1307467d"
PROMPTS = ROOT / "configs/omni_reasoning/prompts-r1.jsonl"
CONFIG = ROOT / "configs/omni_evalkit"
SCORER_FILES = (
    "src/think_gen/natural_evalkit/specs.py",
    "src/think_gen/natural_evalkit/evaluators.py",
    "src/think_gen/natural_evalkit/change.py",
    "src/think_gen/natural_evalkit/measures.py",
    "src/think_gen/natural_evalkit/register.py",
    "src/think_gen/natural_evalkit/video.py",
)

# These are a review index, not substitutions for individual prompts. Item-specific
# directions, values, targets and adaptations remain in each binding_prompt.
REQUIREMENTS = {
    "G-3": "Group by object type and sort each group by size in one row; preserve appearance.",
    "G-5": "Match colors and align centers by straight moves; keep destination markers fixed.",
    "G-8": "Move only the bordered item horizontally below the star; its border follows it.",
    "G-9": "Outline every requested shape within the specified region, with no outside targets.",
    "G-13": "Visit numbered grid markers in order by shortest segments, then reach the goal.",
    "G-15": "Reach the grid goal by a shortest adjacent-cell route avoiding obstacle cells.",
    "G-16": "Visit all required grid markers and then the goal with minimum total path length.",
    "G-18": "Reach the grid destination by a shortest path with the given axis-order tie break.",
    "G-21": (
        "Move the occluder continuously along the specified axis while retaining hidden objects."
    ),
    "G-24": "Translate each object into its fixed silhouette without changing orientation.",
    "G-25": "Rotate each object in place before translating into its stationary silhouette.",
    "G-29": (
        "Identify the requested extremum in a chart or numeric labels and mark its representation."
    ),
    "G-31": "Follow directed graph links from start to goal with minimum edge count.",
    "G-39": "Transfer the frame to the other object while both objects remain stationary.",
    "G-41": "Maximize grid-path total cost without revisiting cells; show all adjacent moves.",
    "G-43": "Identify the named room and mark it with the specified rectangular frame.",
    "G-45": "Collect the named key before reaching its corresponding destination.",
    "G-47": "Collect all required objects and reach the goal along the globally shortest route.",
    "G-51": "Infer the repeating color cycle and produce its next color.",
    "G-54": "Connect same-color objects with matching curves without crossing objects or threads.",
    "G-131": "Infer the displayed sequence and circle the next candidate item.",
    "G-134": "Infer the sequence including shape and size and circle the next candidate.",
    "G-135": "Infer the sequence and mark the candidate that continues it.",
    "G-136": "Mark all and only the objects contained in the overlap of the two regions.",
    "G-138": "Identify and outline the single item whose color occurs exactly once.",
    "G-140": "Infer overlap order and outline only the topmost unobscured shape.",
    "G-147": "Identify the sole object differing in shape and circle it.",
    "G-158": "Identify and circle all hollow, uncapped items.",
    "G-160": "Compare displayed numeric values and circle the largest.",
    "G-161": "Compare object sizes and outline the second largest.",
    "G-167": "Compare all edge lengths and mark the longest edge midpoint only.",
    "G-168": "Select the rectangle with aspect ratio closest to one and circle it.",
    "G-169": "Show intersecting poles and circle their intersection.",
    "G-174": "Arrange all objects in the requested descending size order in one row.",
    "G-189": "Grow the perpendicular through the middle item until both parallel boundaries meet.",
    "G-193": "Infer the pattern and place its next item in the designated answer region.",
    "G-194": "Move both rings to a shared center and preserve the required color relation.",
    "G-202": "Animate the wave and mark all local maxima with the required ring-and-dot marks.",
    "G-206": "Identify the sole five-sided panel and mark it with an inside-out expanding circle.",
    "G-212": "Identify the item facing a different direction and circle it.",
    "G-217": (
        "Identify the specified center item and make its circular mark appear by a smooth fade."
    ),
    "G-218": "Compare triangle angles and circle the largest angle.",
    "G-219": "Identify the leftmost item and circle it.",
    "G-221": "Mark the innermost square with a blue outline using the prescribed transition.",
    "G-222": "Identify the tangent pair and mark the point of tangency.",
    "G-223": "Identify and circle all horizontally oriented items.",
    "G-240": "Add thin black edges to every item lacking them and preserve existing edges.",
    "G-247": "Identify the sole Chinese character and circle it.",
    "G-248": "Identify the sole asymmetric object and circle it.",
    "G-250": "Fill exactly the intersection of all three regions in red.",
    "G-273": "Show fluid/object motion and mark only the higher-density case after settling.",
    "O-5": "Delete only the marked target and preserve the survivors' order and spacing.",
    "O-6": "Rotate about the prescribed pivot in the specified direction to fit the target.",
    "O-9": "Infer the scale analogy and reveal the corresponding scaled object.",
    "O-10": "Infer the style transformation and transition the answer to the matching style.",
    "O-11": "Complete the analogy with the correct color and position.",
    "O-12": "Complete the analogy with the correct color and scale.",
    "O-13": "Apply the demonstrated style change before the demonstrated vertical translation.",
    "O-14": "Complete the analogy with the correct scale and outline style.",
    "O-16": (
        "Move the colored regions or items equally to their midpoint, "
        "show additive overlap color, and stop merged."
    ),
    "O-18": "Apply the given refractive index to extend the refracted ray to the grid boundary.",
    "O-19": "Extend the reflected ray with correct reflection geometry to the image boundary.",
    "O-21": "Select the exact gap-filling piece without rotation and show its placement.",
    "O-22": "Reach the given stack target using topmost-block moves with a minimum move count.",
    "O-23": "Initiate the first object's fall and show the physically connected chain reaction.",
    "O-24": "Show the fall sequence stopping where the gap prevents propagation.",
    "O-25": "Add the instructed brick with target position, orientation and connected studs.",
    "O-27": "Move both objects smoothly and directly into their corresponding destinations.",
    "O-29": "Move only group A; merge eligible groups, conserve counts, and update the scoreboard.",
    "O-30": "Insert in ascending height order and output each zero-based insertion position.",
    "O-31": (
        "Greedily consume the largest eligible target and grow by the specified factor each time."
    ),
    "O-32": "Follow the continuous three-dimensional track smoothly and stop on the final pad.",
    "O-33": "Count every item exactly once and display the total.",
    "O-34": (
        "Draw red center-to-center straight segments in strict numeric order through all points."
    ),
    "O-36": (
        "Translate all objects by the instructed grid displacement simultaneously and in bounds."
    ),
    "O-37": "Set fixed lights on or off according to the item's specified position rule.",
    "O-38": "Retain the majority color unchanged and fade all minority-color items out.",
    "O-43": (
        "Remove only the item or items selected by the given identity, "
        "visual attribute or position; preserve all others exactly."
    ),
    "O-44": "Rotate pieces in place until their pipes form one closed loop; stop when solved.",
    "O-45": "Infer the sequence and replace the question mark with its next item.",
    "O-46": (
        "Place each item into its matching outline in the prescribed order without teleporting."
    ),
    "O-47": "Solve the sliding puzzle in exactly the prescribed moves, using adjacent slides only.",
    "O-49": "Mirror the left pattern into the right region while preserving existing pieces.",
    "O-52": "Show the prescribed countdown and opposite traffic-light states through the switch.",
    "O-53": "Advance the clock by the given interval with the corresponding hand motion.",
    "O-54": "Reach the instructed liquid level and change indicator state at the exact threshold.",
    "O-55": (
        "Orbit the camera by the prescribed angle while keeping the sculpture and elevation fixed."
    ),
    "O-56": "Infer and complete the missing matrix entry while preserving given entries.",
    "O-58": "Clear the target and suffix, delete the target, and return/shift survivors in order.",
    "O-59": "Lower the specified inserted item at its index and shift the ordered suffix right.",
    "O-60": "Replace the specified item using the item's prescribed clear/return stages.",
    "O-61": (
        "Insert the given items at the given positions and satisfy the minimum count constraint."
    ),
    "O-62": (
        "Follow motion from the given height, velocity and gravity for the prescribed duration."
    ),
    "O-64": "Match each object to its corresponding outline and align it.",
    "O-65": "Sort all items by descending size and align them in the designated row.",
    "O-75": (
        "Show damped fluid motion from the given heights to equilibrium with volume conservation."
    ),
    "O-85": (
        "Rotate each plate clockwise by 171 degrees about its centroid at uniform angular speed."
    ),
}

# Only these inherited conflicts have an unambiguous criterion-name match. A link
# identifies the relevant requirement; it does not claim the proxy detects failure.
DIRECT_CONFLICT_CRITERIA = {
    "G-39": ["objects_preserved"],
    "O-36": ["synchronization"],
    "O-54": ["state_matching"],
}

PROXIES = {
    "final_state": {
        "measures": "Reference-relative arrival/departure change and template endpoints.",
        "formula": (
            "region = .7*arrival + .3*departure when start zone exists, else arrival; "
            "final = .5*region + .5*template_endpoint if trackable, else region; "
            "clip(final,0,1)*(1-unexpected)"
        ),
        "does_not_establish": (
            "Object identity, numeric reasoning, legal alternatives, or semantic answer."
        ),
    },
    "process": {
        "measures": (
            "Normalized reference progress-curve agreement, monotonicity and motion centroids."
        ),
        "formula": (
            "timing_score=.7*timing+.3*monotone; process=.5*timing_score+.5*trajectory "
            "for dynamic references, else timing_score"
        ),
        "does_not_establish": (
            "Exact event order/count, legal moves, simultaneous motion, prescribed seconds, "
            "uniform angular speed, or physical laws."
        ),
    },
    "preservation": {
        "measures": "First-frame SSIM and excess final image change outside the task zone.",
        "formula": ".5*first_frame_score + .5*static_score",
        "does_not_establish": (
            "Identity preservation or stationary objects at every intermediate frame."
        ),
    },
    "no_extra": {
        "measures": "Share of final image-change area outside the reference task zone.",
        "formula": "1-unexpected",
        "does_not_establish": "Exact object/mark count or the absence of transient extra actions.",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(path: Path = PROMPTS) -> list[dict]:
    if sha256(path) != PROMPT_SHA256:
        raise ValueError("Prompt manifest differs from the pinned Omni revision")
    rows = [json.loads(line) for line in path.read_text().splitlines() if line]
    ids = [row["item_id"] for row in rows]
    if len(ids) != 409 or len(set(ids)) != 409:
        raise ValueError("Expected exactly 409 unique Omni items")
    if {r["family"] for r in rows} != set(REQUIREMENTS):
        raise ValueError("Expected the exact 97 reviewed Omni families")
    return rows


def reference_conflicts(row: dict) -> list[dict]:
    conflicts = []
    for flag in row["flags"]:
        if flag["type"] not in {"gt_process_conflict", "gt_output_conflict"}:
            continue
        criteria = DIRECT_CONFLICT_CRITERIA.get(row["family"], [])
        conflicts.append(
            {
                "type": flag["type"],
                "evidence": flag["detail"],
                "affected_criteria": criteria,
                "criterion_link_status": "direct_requirement_link"
                if criteria
                else "needs_adjudication",
                "semantic_verdict_status": "inherited_review_finding_not_independently_adjudicated",
                "baseline_detection_status": "unvalidated",
                "score_override": None,
                "exclusion": False,
            }
        )
    return conflicts


def build_items(rows: list[dict]) -> list[dict]:
    return [
        {
            "item_id": row["item_id"],
            "family": row["family"],
            "sample_id": row["sample_id"],
            "bench_split": row["bench_split"],
            "prompt_revision": row["prompt_revision"],
            "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
            "binding_prompt": row["prompt"],
            "video_sha256": row["video_sha256"],
            "flags": row["flags"],
            "domain_edits": row["domain_edits"],
            "reference_conflicts": reference_conflicts(row),
            "reference_semantic_status": (
                "known_conflict_needs_adjudication"
                if reference_conflicts(row)
                else "not_independently_validated"
            ),
            "included": True,
        }
        for row in rows
    ]


def build_contract(rows: list[dict]) -> dict:
    counts = Counter(r["family"] for r in rows)
    families = {}
    for family in sorted(counts, key=lambda f: (f[0], int(f.split("-")[1]))):
        family_rows = [r for r in rows if r["family"] == family]
        kind = evaluator_kind(family)
        route = kind == "NaturalRouteEvaluator"
        families[family] = {
            "item_count": counts[family],
            "bench_split": family_rows[0]["bench_split"],
            "semantic_requirement_summary": REQUIREMENTS[family],
            "authoritative_requirements": "items-r1.jsonl:binding_prompt for each item",
            "evaluator_class": kind,
            "validation_status": "baseline_unvalidated_on_omni",
            "criterion_semantic_audit": (
                "pending; inherited names are not executable semantic checks"
            ),
            "criteria": [
                {
                    "name": name,
                    "weight": weight,
                    "component": COMPONENT_NAMES[component],
                    "implemented_measurement": (
                        "route_" + COMPONENT_NAMES[component]
                        if route and component in {"F", "P"}
                        else COMPONENT_NAMES[component]
                    ),
                    "semantic_validation_status": "unvalidated",
                    "independent_criterion_measurement": False,
                }
                for name, weight, component in FAMILY_SPECS[family]
            ],
            "component_weights": family_weights(family),
            "known_reference_conflict_item_ids": [
                r["item_id"] for r in family_rows if reference_conflicts(r)
            ],
            "domain_adaptation_item_ids": [r["item_id"] for r in family_rows if r["domain_edits"]],
        }
    return {
        "schema_version": 1,
        "contract_revision": REVISION,
        "purpose": (
            "Omni scope freeze and auditable baseline specification, not validated semantic scoring"
        ),
        "pins": {
            "dataset_repo": DATASET_REPO,
            "dataset_revision": DATASET_COMMIT,
            "prompt_revision": "omni-reasoning-r1",
            "prompt_manifest_sha256": PROMPT_SHA256,
            "selection_snapshot_sha256": (
                "35d55b4480b95dc2d3c77eb4683ff0fea2b4adb21cddf6e98622fcef5f850652"
            ),
            "upstream_evalkit_commit": "275472f",
            "upstream_pin_evidence": (
                "src/think_gen/natural_evalkit/specs.py inherited criterion table"
            ),
            "scorer_file_sha256": {p: sha256(ROOT / p) for p in SCORER_FILES},
            "dependency_lock_sha256": sha256(ROOT / "uv.lock"),
            "runtime_pin_policy": (
                "Each execution must record installed versions and code hashes separately."
            ),
        },
        "scope": {
            "item_count": len(rows),
            "family_count": len(families),
            "canonical_item_count": 500,
            "outside_release_count": 91,
            "split_counts": dict(Counter(r["bench_split"] for r in rows)),
            "item_ids": [r["item_id"] for r in rows],
            "known_reference_conflict_items": sum(bool(reference_conflicts(r)) for r in rows),
            "inclusion_policy": "All 409 retained; flags do not exclude or waive scores.",
        },
        "task_policy": {
            "authority": "Revised item prompt, given first frame, and recorded domain adaptations.",
            "allowed_alternatives": (
                "Every solution satisfying the prompt is valid, including "
                "alternative optimal routes."
            ),
            "reference_role": "Visual baseline comparator; semantic correctness is not guaranteed.",
            "source_ambiguity": "Inherited caveat; must be rechecked in the natural scene.",
            "conflict_policy": (
                "Retain prompt requirements and record conflicts; no automatic score override."
            ),
            "adaptations": (
                "Only changes recorded per item are permitted; preserve required logical stages."
            ),
            "model_input_boundary": "Only model_inputs.jsonl fields may condition generation.",
        },
        "control_policy": {
            "identity": (
                "Pipeline and self-consistency diagnostic, not proof of semantic correctness."
            ),
            "legacy_battery": "Blender control validation does not validate Omni scoring.",
            "synthetic_negatives": "Diagnostic perturbations need task-specific validity review.",
            "retiming": (
                "Not automatically a nuisance when seconds, rates, countdowns or "
                "physics are prescribed."
            ),
            "noise_and_color": (
                "Must preserve task-relevant marks, colors and numbers before labeling as nuisance."
            ),
            "subset": (
                "Purposive diagnostics only; never use for unbiased model ranking or "
                "held-out validation."
            ),
        },
        "baseline_limitations": [
            (
                "89 families share generic change-field measurements; eight use a "
                "reference-route proxy."
            ),
            (
                "Multiple semantic criteria share each component score and are not "
                "independently measured."
            ),
            (
                "Working resize is 512 by 512 and distorts 1280 by 720 geometry; "
                "retained for baseline comparability."
            ),
            (
                "At most 100 evenly sampled frames and 24 normalized curve points "
                "can miss short events."
            ),
            "Normalized time and alignment do not establish real-time physical correctness.",
            "Reference-relative route comparison can penalize a valid alternative solution.",
            "Hands, occlusion, camera changes and lighting may dominate image-change masks.",
            "Small or absent visible reference changes may make the comparator unmeasurable.",
            "Semantic verdicts and scores for known reference conflicts remain unadjudicated.",
        ],
        "component_proxy_definitions": PROXIES,
        "route_proxy_overrides": {
            "route_final_state": ".5*generic_final_state + .5*endpoint_agreement*(1-unexpected)",
            "route_process": (
                "(order_weight*reference_waypoints + "
                "(1-order_weight)*length_ratio)*(.85+.15*axis_alignment)"
            ),
            "does_not_establish": (
                "Graph legality, independent shortest-path optimality, costs, or all "
                "legal alternatives."
            ),
            "implementation": "src/think_gen/natural_evalkit/evaluators.py:NaturalRouteEvaluator",
        },
        "families": families,
    }


def load_contract(path: Path = CONFIG / "contract-r1.json") -> dict:
    contract = json.loads(Path(path).read_text())
    if contract["contract_revision"] != REVISION:
        raise ValueError("Unsupported Omni scoring contract")
    if contract["pins"]["dataset_revision"] != DATASET_COMMIT:
        raise ValueError("Unexpected dataset revision")
    return contract


def validate_subset(subset: dict, rows: list[dict]) -> None:
    known = {r["item_id"] for r in rows}
    ids = subset["item_ids"]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate subset item")
    if set(ids) - known:
        raise ValueError("Unknown subset item")
    if subset["dataset_revision"] != DATASET_COMMIT:
        raise ValueError("Subset dataset revision differs")
    if len(ids) != subset["item_count"]:
        raise ValueError("Subset item count differs")
    if len({i.split("/")[0] for i in ids}) != subset["family_count"]:
        raise ValueError("Subset family count differs")
    if [r["item_id"] for r in subset["selected_items"]] != ids:
        raise ValueError("Subset rationale inventory differs")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = load_rows()
    validate_subset(json.loads((CONFIG / "subset-r1.json").read_text()), rows)
    outputs = {
        CONFIG / "contract-r1.json": json.dumps(build_contract(rows), indent=2) + "\n",
        CONFIG / "items-r1.jsonl": "".join(json.dumps(r) + "\n" for r in build_items(rows)),
    }
    for path, content in outputs.items():
        if args.check:
            if path.read_text() != content:
                raise ValueError(f"Stale contract artifact: {path.relative_to(ROOT)}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
    print(json.dumps({"contract": REVISION, "items": 409, "families": 97, "checked": args.check}))


if __name__ == "__main__":
    main()
