#!/usr/bin/env python3
"""Assemble the per-family ideation files into the one registry the runner reads.

The planning phase writes ``docs/real-omni-v3/ideation/<FAMILY>.json``, one file per family,
each holding that family's three stagings.  The runner wants a single
``outputs/analysis/natural_variants_v3.json`` keyed by family.  This does that join and
refuses to write a registry that would fail at scale rather than at item 900:

* every family the bench has must be present, with exactly ``--variants`` stagings, and no two
  ideation files may claim the same family -- a repair file saved beside the original would
  otherwise replace it in a dict and take its stagings out of the campaign without a word;
* no ``key`` and no ``domain_tag`` may repeat anywhere in the 300 -- two stagings sharing a key
  would share an output directory, and two sharing a domain are one staging counted twice;
* every staging must carry the fields ``bench500.bind`` and ``generic_theme.prompt_first``
  actually read, so a missing ``motion`` surfaces here and not as a blank video prompt.

It writes nothing when anything fails, because a half-good registry is worse than none: the
runner is idempotent and would happily spend on the good half before anyone read the error.

Example:
    python scripts/natural_alt/bench500_assemble.py
    python scripts/natural_alt/bench500_assemble.py --ideation docs/real-omni-v3/ideation \\
        --out outputs/analysis/natural_variants_v3.json --expect 100
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bench500  # noqa: E402

logger = logging.getLogger(__name__)

REPO = SCRIPT_DIR.parents[1]
DEFAULT_IDEATION = REPO / "docs" / "real-omni-v3" / "ideation"
DEFAULT_OUT = REPO / "outputs" / "analysis" / "natural_variants_v3.json"

# what the runner reads without a default; a staging missing any of these fails at render time
REQUIRED = ("key", "scene", "camera", "ground_abstract", "ground", "elements", "motion")
# ``domain_tag`` is separate: the runner only records it, so a missing one costs nothing at
# render time and everything at campaign level -- it is the identity the 300-way distinctness
# rule is written over, and a staging without one slips past that rule unexamined
REQUIRED_TAG = "domain_tag"
# ``kind`` defaults to "static" in the runner.  Required here anyway, and deliberately: a
# mover written without it becomes a static object silently, and the clip is paid for first.
REQUIRED_ELEMENT = ("abstract", "real", "kind")


def load(ideation: Path) -> dict[str, list[dict[str, Any]]]:
    """Family -> its stagings, from one file per family.

    Raises:
        ValueError: A file is not JSON, has no ``variants`` list, or claims a family another
            file already claimed.  The last is the quiet one: ``out[fam] = variants`` would
            drop the earlier file's three stagings and leave the family counts looking right.
    """
    out: dict[str, list[dict[str, Any]]] = {}
    src: dict[str, str] = {}
    for f in sorted(ideation.glob("*.json")):
        if f.name == "index.json":
            continue
        try:
            d = json.loads(f.read_text())
        except json.JSONDecodeError as exc:
            raise ValueError(f"{f.name}: not valid JSON ({exc})") from None
        fam = d.get("family") or f.stem
        variants = d.get("variants")
        if not isinstance(variants, list):
            raise ValueError(f"{f.name}: no 'variants' list")
        if fam in out:
            raise ValueError(f"{f.name} and {src[fam]} both claim family {fam!r}")
        out[fam] = variants
        src[fam] = f.name
    return out


def problems(
    variants: dict[str, list[dict[str, Any]]], families: list[str], expect: int
) -> list[str]:
    """Everything wrong with the assembled set, as messages."""
    bad: list[str] = []
    missing = sorted(set(families) - set(variants))
    if missing:
        bad.append(f"{len(missing)} families have no ideation file: {', '.join(missing)}")
    extra = sorted(set(variants) - set(families))
    if extra:
        bad.append(f"{len(extra)} ideation files name a family the bench does not have: {extra}")
    keys = Counter()
    tags = Counter()
    for fam, vs in sorted(variants.items()):
        if len(vs) != expect:
            bad.append(f"{fam}: {len(vs)} stagings, expected {expect}")
        for k, v in enumerate(vs):
            where = f"{fam}[{k}]"
            for field in (*REQUIRED, REQUIRED_TAG):
                if not v.get(field):
                    bad.append(f"{where}: missing {field!r}")
            for j, e in enumerate(v.get("elements") or []):
                for field in REQUIRED_ELEMENT:
                    if not e.get(field):
                        bad.append(f"{where}.elements[{j}]: missing {field!r}")
            if v.get("key"):
                keys[v["key"]] += 1
            # counted only when present: a blank tag is already reported above, and folding it
            # onto the key would let a staging with no domain sit out the distinctness check
            if v.get(REQUIRED_TAG):
                tags[v[REQUIRED_TAG]] += 1
    for key, n in sorted(keys.items()):
        if n > 1:
            bad.append(f"key {key!r} used by {n} stagings; it names the output directory")
    for tag, n in sorted(tags.items()):
        if n > 1:
            bad.append(f"domain_tag {tag!r} used by {n} stagings; the 300 must be distinct")
    return bad


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--ideation", type=Path, default=DEFAULT_IDEATION)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--bench-root", type=Path, default=bench500.DEFAULT_BENCH)
    p.add_argument("--variants", type=int, default=3, help="stagings expected per family")
    p.add_argument("--expect", type=int, default=100, help="families expected")
    p.add_argument("--force", action="store_true", help="write even with problems (do not)")
    a = p.parse_args(argv)
    try:
        variants = load(a.ideation)
    except ValueError as exc:
        # a load failure is still a refusal to write, and it reads better than a traceback
        logger.error("%s", exc)
        logger.error("writing nothing: the ideation directory could not be read as one set")
        return 1
    families = sorted({i.family for i in bench500.list_items(a.bench_root)})
    if len(families) != a.expect:
        logger.warning("bench has %d families, expected %d", len(families), a.expect)
    bad = problems(variants, families, a.variants)
    for msg in bad:
        logger.error("%s", msg)
    n = sum(len(v) for v in variants.values())
    logger.info("%d families, %d stagings, %d problems", len(variants), n, len(bad))
    if bad and not a.force:
        logger.error("writing nothing: a half-good registry is worse than none, since the runner")
        logger.error("is idempotent and would spend on the good half before anyone read this")
        return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(
        json.dumps(
            {
                fam: {"family": fam, "variants": vs}
                for fam, vs in sorted(variants.items())
                if fam in set(families)
            },
            indent=1,
        )
    )
    logger.info("wrote %s", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
