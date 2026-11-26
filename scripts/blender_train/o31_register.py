"""O-31 source-defect register (plan section 5.3, D6) over all 10,000 clips.

Counts, per clip, against the v8 prompt ("a black ball and several colored balls of
different sizes. The black ball can eat balls that are smaller than itself. After eating a
ball, the black ball grows larger. Find the correct sequence to eat all colored balls"):

* ``eats_not_smaller`` - the recorded sequence eats a ball not strictly smaller than the
  black ball at that step; ``no_feasible_order`` - no eating order satisfies the rule at all
  (then re-solving cannot help and D6 excludes the clip);
* ``multiple_orders`` - more than one order satisfies the rule (the source always eats
  smallest-first, which the prompt does not state; followed, not a defect);
* ``equal_prey_sizes`` - two prey of identical size ("of different sizes" is false);
* ``smallest_first`` - the recorded order is smallest-remaining-first.

Also measures the design's starting-layout clearance (``designs/o31.relax``: balls pushed
apart after the diameter offset). Writes ``src/think_gen/blender_train/adapters/data/
o31_register.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o31_register.py
"""

from __future__ import annotations

import itertools
import json
import logging
from pathlib import Path

from think_gen.blender_train.adapters import o31
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)
OUT = Path("src/think_gen/blender_train/adapters/data/o31_register.json")


def relax_stats(rec: object) -> float:
    """Largest starting-layout displacement of the design (canvas px)."""
    from think_gen.blender_train.blender.designs import o31 as design

    return design.layout(rec)["relaxed_px"]


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    counts = {
        "clips": 0,
        "eats_not_smaller": 0,
        "no_feasible_order": 0,
        "multiple_orders": 0,
        "equal_prey_sizes": 0,
        "smallest_first": 0,
        "relaxed_clips": 0,
    }
    excluded, relax_max = [], 0.0
    for clip in iter_family(o31.FAMILY):
        counts["clips"] += 1
        rec = o31.g1_record(clip)
        prey = [e for e in rec.entities if e.kind == "prey_ball"]
        sizes = [e.attrs["size"] for e in prey]
        d0 = rec.entity("black_ball").attrs["initial_size"]
        order = list(range(len(sizes)))
        if not o31.feasible(d0, sizes, order):
            counts["eats_not_smaller"] += 1
            if not o31.any_feasible(d0, sizes):
                counts["no_feasible_order"] += 1
                excluded.append(clip.clip_id)
        n_ok = sum(o31.feasible(d0, sizes, list(p)) for p in itertools.permutations(order))
        counts["multiple_orders"] += n_ok > 1
        counts["equal_prey_sizes"] += len(set(sizes)) < len(sizes)
        counts["smallest_first"] += sizes == sorted(sizes)
        if clip.clip_id not in excluded:
            shift = relax_stats(rec)
            relax_max = max(relax_max, shift)
            counts["relaxed_clips"] += shift > 0.01
    report = {
        "family": o31.FAMILY,
        "counts": counts,
        "relaxed_max_px": round(relax_max, 2),
        "policy": {
            "eats_not_smaller": "exclude (D6): no order satisfies the stated rule",
            "multiple_orders": "follow the clip (smallest-first); not stated by v8 by ruling",
            "equal_prey_sizes": "follow the clip",
        },
        "excluded": excluded,
    }
    OUT.write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "excluded"}))


if __name__ == "__main__":
    main()
