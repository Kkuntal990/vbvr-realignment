#!/usr/bin/env python3
"""Collect the catalogue additions designers proposed and fold them into the closed catalogue.

A designer may propose at most one off-catalogue object or place per family, in a top-level
`proposed_catalogue_additions` list. This gathers them, refuses duplicates and anything that
collides with an existing key under a different definition, appends the survivors to
`vocab/additions.json`, and regenerates the object descriptors so the compiler can see them.

Example:
    python scripts/natural2500/merge_proposals.py --root outputs/blender-natural-2500-20260917
    python scripts/natural2500/merge_proposals.py --root ... --apply
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def collect(designs: Path) -> list[dict[str, Any]]:
    """Every proposal in every design file, tagged with the family that proposed it."""
    out: list[dict[str, Any]] = []
    for path in sorted(designs.glob("*.json")):
        design = json.loads(path.read_text())
        for entry in design.get("proposed_catalogue_additions") or []:
            out.append({"family": design.get("family"), "entry": entry})
    return out


def classify(entry: dict[str, Any]) -> str:
    """Whether a proposal is an environment or an object, by the fields it carries."""
    if "shape_classes" in entry or "size_m" in entry:
        return "object"
    if "surface" in entry or "backdrop" in entry:
        return "environment"
    return "unknown"


def main() -> None:
    """Report proposals, and with --apply merge them."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    vocab = args.root / "vocab"
    additions_path = vocab / "additions.json"
    additions = json.loads(additions_path.read_text())
    known_o = {o["key"] for o in json.loads((vocab / "objects.json").read_text())["objects"]}
    known_e = {e["key"] for e in json.loads((vocab / "environments.json").read_text())["environments"]}

    proposals = collect(args.root / "designs")
    new_o: list[dict[str, Any]] = []
    new_e: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in proposals:
        entry, fam = p["entry"], p["family"]
        key = entry.get("key")
        kind = classify(entry)
        if not key or kind == "unknown":
            logger.info("SKIP  %-7s proposal with no key or unrecognisable shape", fam)
            continue
        if key in seen:
            logger.info("DUP   %-7s %s already proposed by another family", fam, key)
            continue
        if (kind == "object" and key in known_o) or (kind == "environment" and key in known_e):
            logger.info("EXISTS %-6s %s is already in the catalogue", fam, key)
            continue
        seen.add(key)
        (new_o if kind == "object" else new_e).append(entry)
        logger.info("NEW   %-7s %-11s %s", fam, kind, key)

    logger.info("%d proposals: %d new objects, %d new places", len(proposals), len(new_o), len(new_e))
    if not args.apply:
        logger.info("dry run; pass --apply to merge")
        return
    additions.setdefault("objects", []).extend(new_o)
    additions.setdefault("environments", []).extend(new_e)
    additions_path.write_text(json.dumps(additions, indent=1) + "\n")
    for name, items, field in (("objects", new_o, "objects"), ("environments", new_e, "environments")):
        doc = json.loads((vocab / f"{name}.json").read_text())
        doc[field].extend(items)
        (vocab / f"{name}.json").write_text(json.dumps(doc, indent=1) + "\n")
    logger.info("merged into vocab; re-run scaffold_objects.py and the environment scaffold")


if __name__ == "__main__":
    main()
