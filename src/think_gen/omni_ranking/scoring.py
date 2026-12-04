"""Visible-dimension scoring and configuration/family-balanced aggregation."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean

DIMENSIONS = ("domain", "initial", "final", "trajectory", "coherence")


def transfer_index(scores: dict) -> float | None:
    """Limit domain quality by the weakest preservation/coherence dimension."""
    if any(type(scores.get(k)) is not int or scores[k] not in range(1, 6) for k in DIMENSIONS):
        return None
    domain = (scores["domain"] - 1) / 4
    fidelity = (min(scores[k] for k in DIMENSIONS if k != "domain") - 1) / 4
    return 100 * domain * fidelity


def aggregate(results: list[dict], key: str) -> list[dict]:
    """Average seeds within request configuration, configurations within family, then families."""
    groups = defaultdict(list)
    for result in results:
        if result["scope"] == "full_sequence" and result["kind"] == "original_generation":
            groups[result[key]].append(result)
    rows = []
    for name, members in groups.items():
        evaluated = [r for r in members if r.get("index") is not None]
        family_config = defaultdict(lambda: defaultdict(list))
        for r in evaluated:
            family_config[r["family"]][r["configuration_group"]].append(r)
        family_means = {}
        dimension_means = defaultdict(list)
        for family, configs in family_config.items():
            family_means[family] = mean(mean(r["index"] for r in c) for c in configs.values())
            for dimension in DIMENSIONS:
                dimension_means[dimension].append(
                    mean(mean(r["scores"][dimension] for r in c) for c in configs.values())
                )
        rows.append(
            {
                "method": name,
                "videos": len(members),
                "evaluated": len(evaluated),
                "families": sorted({r["family"] for r in members}),
                "configurations": len({r["configuration_group"] for r in members}),
                "index": mean(family_means.values()) if family_means else None,
                "scores": {d: mean(v) for d, v in dimension_means.items()},
                "family_indices": family_means,
                "joint_high_ratings": sum(
                    all(r["scores"][d] >= 4 for d in DIMENSIONS) for r in evaluated
                ),
                "models": sorted({r["model"] for r in members}),
                "best_id": max(evaluated, key=lambda r: r["index"])["id"] if evaluated else None,
                "worst_id": min(evaluated, key=lambda r: r["index"])["id"] if evaluated else None,
            }
        )
    return sorted(rows, key=lambda r: (r["index"] is None, -(r["index"] or 0), r["method"]))


def matched_comparisons(rows: list[dict]) -> list[dict]:
    """Compare methods only on their overlapping observed families."""
    comparisons = []
    for i, left in enumerate(rows):
        for right in rows[i + 1 :]:
            overlap = sorted(set(left["family_indices"]) & set(right["family_indices"]))
            if not overlap:
                continue
            differences = {
                f: left["family_indices"][f] - right["family_indices"][f] for f in overlap
            }
            comparisons.append(
                {
                    "left": left["method"],
                    "right": right["method"],
                    "families": overlap,
                    "difference_left_minus_right": mean(differences.values()),
                    "family_differences": differences,
                }
            )
    return comparisons
