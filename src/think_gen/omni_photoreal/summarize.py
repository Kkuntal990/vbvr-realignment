"""Tabulate every draw of a run: arm, gate flags, review flags, realism.

Usage:
    python -m think_gen.omni_photoreal.summarize --run smoke-20260925
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from think_gen.omni_photoreal.run import RUN_ROOT

# A draw is CLEAN when no deterministic gate fires and the review finds no added, missing or
# changed object. Realism is reported, not required, until owner verdicts calibrate it.
# Owner rule 2026-09-25: similar motion + plausible physics + same outcome, not pixel-exact.
BLOCKING_REVIEW = {
    "count_mismatch", "added_object", "missing_object", "ending_differs",
    "motion_dissimilar", "implausible_physics", "outcome_differs",
}  # fmt: skip
ADVISORY_GATES = {"barely_restyled", "ending_far_off", "invented_event"}  # hints for the review


def rows(run_dir: Path) -> list[dict[str, Any]]:
    """One row per attempt that produced a video."""
    out = []
    for result_path in sorted(run_dir.glob("*/*/attempt-*/result.json")):
        attempt = result_path.parent
        result = json.loads(result_path.read_text())
        if result.get("status") == "not_sent":
            continue
        if result.get("status") != "ok":
            out.append({"item": result["item"], "attempt": attempt.name, "status": "error"})
            continue
        gates = (
            json.loads((attempt / "gates.json").read_text())
            if (attempt / "gates.json").exists()
            else {}
        )
        review = (
            json.loads((attempt / "review.json").read_text())
            if (attempt / "review.json").exists()
            else {}
        )
        gate_flags = [f for f in gates.get("flags", []) if f not in ADVISORY_GATES]
        review_flags = [f for f in review.get("flags", []) if f in BLOCKING_REVIEW]
        out.append(
            {
                "item": result["item"],
                "attempt": attempt.name,
                "arm": result.get("arm", "faithful"),
                "status": "ok",
                "gate_flags": gate_flags,
                "review_flags": review_flags,
                "realism": review.get("realism"),
                "clean": bool(gates) and bool(review) and not gate_flags and not review_flags,
                "added": review.get("added_in_draw", []),
                "ending": review.get("ending_difference", ""),
            }
        )
    return out


def main() -> None:
    """Print the per-draw table and per-arm totals."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    table = rows(RUN_ROOT / args.run)
    for row in table:
        if row["status"] != "ok":
            print(f"{row['item']:11s} {row['attempt']:11s} ERROR")
            continue
        verdict = "CLEAN" if row["clean"] else "flag "
        print(
            f"{row['item']:11s} {row['attempt']:11s} {row['arm']:28s} {verdict} "
            f"realism={row['realism']}  gates={row['gate_flags']}  review={row['review_flags']}"
        )
    by_arm: dict[str, list[bool]] = defaultdict(list)
    for row in table:
        if row["status"] == "ok":
            by_arm[row["arm"]].append(row["clean"])
    print()
    for arm, cleans in sorted(by_arm.items()):
        print(f"{arm:28s} clean {sum(cleans)}/{len(cleans)}")


if __name__ == "__main__":
    main()
