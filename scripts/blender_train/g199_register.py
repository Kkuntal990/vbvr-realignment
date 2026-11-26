"""G-199 source-defect register (plan 5.3, policy D6) over all 10,000 clips.

Counts, per clip, the register classes of :func:`think_gen.blender_train.adapters.g199.classify`
(``end_on_stroke`` followed, ``touch_uncircled`` refused, ``unmatched_point``), the generator
rule's agreement with the labels, the true crossings whose overshoot past the other centre
line is small (the reason the end-on-stroke labels are followed), and the distinct v8 prompts
(the design's phrase rules must match every one).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g199_register.py --out <json>
"""

from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from pathlib import Path

from think_gen.blender_train.adapters import g199
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    flags: Counter = Counter()
    prompts: Counter = Counter()
    examples: dict[str, list[str]] = {}
    rule_mismatch = []
    small_true = Counter()
    shortfall = []
    n = 0
    for clip in iter_family("G-199"):
        n += 1
        prompts[clip.prompt] += 1
        p = clip.parameters
        reg = g199.classify(p["lines"], p["intersections"])
        for f in reg["flags"]:
            flags[f] += 1
            examples.setdefault(f, [])
            if len(examples[f]) < 12:
                examples[f].append(clip.clip_id)
        if set(reg["flags"]) >= {"end_on_stroke", "touch_uncircled"}:
            flags["both"] += 1
        labelled = {k for k in reg["matched"] if k is not None}
        for k, g in enumerate(reg["pairs"]):
            if (k in labelled) != g["rule"]:
                rule_mismatch.append((clip.clip_id, g["i"], g["j"]))
            m = min(g["margin_a"], g["margin_b"])
            if k in labelled and m < 0:
                shortfall.append(-m)
            if m >= 0:
                for b in (1, 2, 4, 7):
                    if m < b:
                        small_true[b] += 1
    shortfall.sort()
    report = {
        "family": "G-199",
        "clips": n,
        "flags": dict(flags),
        "examples": examples,
        "rule_mismatch_pairs": len(rule_mismatch),
        "rule_mismatch_examples": rule_mismatch[:20],
        "end_on_stroke_points": len(shortfall),
        "end_on_stroke_shortfall_max": round(shortfall[-1], 3) if shortfall else None,
        "true_crossings_overshoot_lt": {str(k): v for k, v in sorted(small_true.items())},
        "prompts": dict(prompts),
    }
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "examples"}))


if __name__ == "__main__":
    main()
