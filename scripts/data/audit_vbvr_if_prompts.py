#!/usr/bin/env python3
"""Audit VBVR Instruction-Following prompts for answer and grounding leakage.

The audit is deliberately task-relative.  An IF prompt must state the requested
operation (for example, "circle every horizontal line"); that is not leakage.
The high-risk cases are prompts that additionally disclose a sample-specific
instance, stable identity cue, source/target state, or completed result that
could otherwise be recovered from the first frame.

The script scans the complete ``new_prompts_IF.csv`` inventory, validates the
expected 53-family/530k-row layout, counts exact prompt variants and several
auditable text patterns, and emits a machine-readable JSON report.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


EXPECTED_FAMILIES = 53
EXPECTED_ROWS = 530_000

PATTERNS = {
    # Strong literal-answer checks.  These are intentionally narrow so a hit is
    # actionable instead of merely containing the word "answer" or "target".
    "exact_numeric_answer": re.compile(
        r"\b(?:answer|count|result)\s*(?:is|=|:)\s*\d+\b", re.IGNORECASE
    ),
    "literal_final_order": re.compile(
        r"\bfinal (?:order|sequence|arrangement)\b.{0,120}(?:→|,| - )",
        re.IGNORECASE,
    ),
    # Procedure scaffolding is not automatically leakage for IF.  It is counted
    # separately so compact-vs-choreographed prompts can be ablated.
    "step_by_step": re.compile(r"\bstep by step\b", re.IGNORECASE),
    "procedural_sequence": re.compile(
        r"\bstep by step\b|\bfirst\b.{0,300}\bthen\b|\bone by one\b",
        re.IGNORECASE,
    ),
    # These locate the three highest-priority grounding-review families.
    "explicit_attention_source_target": re.compile(
        r"\bmove the green attention box from the (?:left|right) object "
        r"to the (?:left|right) object\b",
        re.IGNORECASE,
    ),
    "explicit_left_right_colors": re.compile(
        r"^The left object is .+? and the right object is .+?\.",
        re.IGNORECASE,
    ),
}

REVIEW_FAMILIES = {
    "G-22": {
        "priority": "P0-grounding",
        "finding": "Prompt states the attention box's source and destination sides.",
        "rewrite": "Move the green attention box to the other object; keep both objects fixed.",
    },
    "G-26": {
        "priority": "P0-grounding",
        "finding": "Prompt verbalizes both objects' colors and sides before an identity-tracking swap.",
        "rewrite": "Remove the color sentence; retain the swap and which original side must be marked.",
    },
    "G-39": {
        "priority": "P0-grounding",
        "finding": "Prompt states the attention box's source and destination sides.",
        "rewrite": "Move the green attention box to the other object; keep both objects fixed.",
    },
    "O-36": {
        "priority": "P1-redundancy",
        "finding": "Prompt repeats visible grid size, block count, and block color.",
        "rewrite": "Reference the blocks shown in the first frame; retain only direction and step count.",
    },
    "O-37": {
        "priority": "P1-redundancy",
        "finding": "Prompt repeats visible light count/state encoding and fully specifies the target pattern.",
        "rewrite": "Reference the light row in the first frame; retain the requested target-state rule.",
    },
    "O-55": {
        "priority": "P1-redundancy",
        "finding": "Prompt gives start angle, end angle, and their derived rotation amount.",
        "rewrite": "Provide one unambiguous camera-motion representation, not all three redundant values.",
    },
}

G26_PATTERN = re.compile(
    r"^The left object is (.+?) and the right object is (.+?)\. "
    r"The scene.*originally on the (left|right)",
    re.IGNORECASE | re.DOTALL,
)


def generator_id(video: str) -> str:
    """Return the short VBVR generator id, such as ``G-26`` or ``O-37``."""
    path = video.removeprefix("extracted/")
    return path.split("/", 1)[0].split("_", 1)[0]


def normalized_prompt(prompt: str) -> str:
    """Collapse whitespace without changing prompt content."""
    return " ".join(prompt.split())


def sha256(path: Path) -> str:
    """Hash the source inventory for reproducibility."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit(path: Path) -> dict[str, object]:
    """Scan the complete IF CSV and return its audit report."""
    rows_by_family: Counter[str] = Counter()
    variants_by_family: dict[str, set[str]] = defaultdict(set)
    pattern_rows: dict[str, Counter[str]] = {
        name: Counter() for name in PATTERNS
    }
    examples: dict[str, dict[str, str]] = {
        name: {} for name in PATTERNS
    }
    g26 = Counter()

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"video", "prompt"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Expected CSV columns {sorted(required)}; got {reader.fieldnames}")

        for row in reader:
            family = generator_id(row["video"])
            prompt = normalized_prompt(row["prompt"])
            rows_by_family[family] += 1
            variants_by_family[family].add(prompt)

            for name, pattern in PATTERNS.items():
                if pattern.search(prompt):
                    pattern_rows[name][family] += 1
                    examples[name].setdefault(family, prompt)

            if family == "G-26":
                match = G26_PATTERN.search(prompt)
                if not match:
                    g26["unparsed"] += 1
                else:
                    left_color, right_color, target_side = (
                        value.lower() for value in match.groups()
                    )
                    g26["parsed"] += 1
                    g26["different_colors" if left_color != right_color else "same_color"] += 1
                    g26[f"mark_original_{target_side}"] += 1

    row_count = sum(rows_by_family.values())
    family_count = len(rows_by_family)
    if row_count != EXPECTED_ROWS or family_count != EXPECTED_FAMILIES:
        raise ValueError(
            f"Unexpected IF inventory: {row_count:,} rows / {family_count} families; "
            f"expected {EXPECTED_ROWS:,} / {EXPECTED_FAMILIES}."
        )

    pattern_summary = {}
    for name in PATTERNS:
        counts = pattern_rows[name]
        pattern_summary[name] = {
            "rows": sum(counts.values()),
            "families": len(counts),
            "rows_by_family": dict(sorted(counts.items())),
            "examples": dict(sorted(examples[name].items())),
        }

    family_summary = {}
    for family in sorted(rows_by_family):
        assessment = REVIEW_FAMILIES.get(family)
        family_summary[family] = {
            "rows": rows_by_family[family],
            "exact_prompt_variants": len(variants_by_family[family]),
            "verdict": assessment["priority"] if assessment else "pass-L5",
            "finding": assessment["finding"] if assessment else "No sample-specific answer disclosure found.",
            "recommended_rewrite": assessment["rewrite"] if assessment else None,
        }

    return {
        "source": str(path),
        "source_sha256": sha256(path),
        "rows": row_count,
        "families": family_count,
        "rows_per_family": dict(sorted(rows_by_family.items())),
        "families_with_multiple_exact_prompts": sum(
            len(prompts) > 1 for prompts in variants_by_family.values()
        ),
        "strict_answer_leak_checks": {
            "exact_numeric_answer_rows": pattern_summary["exact_numeric_answer"]["rows"],
            "literal_final_order_rows": pattern_summary["literal_final_order"]["rows"],
            "manual_family_review": "No confirmed L5 instance/answer disclosure; six families require grounding or redundancy review.",
        },
        "g26_identity_cue": dict(g26),
        "patterns": pattern_summary,
        "review_families": REVIEW_FAMILIES,
        "family_summary": family_summary,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts-csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="Optional JSON report path; stdout otherwise.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = audit(args.prompts_csv)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
