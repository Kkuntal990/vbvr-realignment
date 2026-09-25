#!/usr/bin/env python3
"""Turn natural-2500 design files into ``bench500-card/v2`` family cards.

The design file is the human artefact: five richly described variants per family. The card is what
the compiler eats. This converter carries across the v1 card's sample-invariant half (task,
elements, dynamics, recovery, plugin) and rewrites `domains` from the designs, binding each element
to its catalogue object key, its colour rule and, for exactly one sized object per domain, the
scale anchor.

Example:
    python scripts/natural2500/designs_to_cards.py \
        --designs outputs/blender-natural-2500-20260917/designs \
        --v1-cards configs/bench500/families \
        --out configs/bench500/families-v2 --report outputs/.../cards_report.json
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CARD_SCHEMA_V2 = "bench500-card/v2"
CARRY_OVER = (
    "family",
    "split",
    "generator",
    "task",
    "reasoning_type",
    "tier",
    "view",
    "elements",
    "roles_vocab",
    "dynamics",
    "recovery",
    "risks",
)
SIZED_KINDS = {"solid", "flat_item", "container", "vehicle"}


def key_prefix(family: str) -> str:
    """Domain-key prefix the card validator expects, e.g. 'o24_' for O-24."""
    return family.replace("-", "").lower() + "_"


def pick_scale_anchor(objects: list[dict[str, Any]], catalogue: dict[str, Any]) -> str | None:
    """Element id of the one object that sets metres-per-pixel for the staging.

    The anchor must be a sized solid whose real size is not negotiable; the hero mover is the
    natural choice, falling back to the first sized object bound in the domain.
    """
    sized = [
        o
        for o in objects
        if not o.get("drop")
        and catalogue.get(o.get("object_class"), {}).get("kind") in SIZED_KINDS
    ]
    for o in sized:
        if o.get("answer_role") in {"mover", "answer"}:
            return o["element_id"]
    return sized[0]["element_id"] if sized else None


def domain_from_variant(
    variant: dict[str, Any], family: str, catalogue: dict[str, Any]
) -> dict[str, Any]:
    """Build one card domain from one design variant."""
    objects = [o for o in variant.get("objects", []) if not o.get("drop")]
    anchor = pick_scale_anchor(objects, catalogue)
    element_map = []
    for o in objects:
        element_map.append(
            {
                "element": o["element_id"],
                "object": o["object_class"],
                "colour_rule": o.get("colour_binding", "keep_hue"),
                "overrides": o.get("overrides", {}),
                "pose_deg": o.get("pose_deg"),
                "scale_anchor": o["element_id"] == anchor,
                "notes": "; ".join(o.get("construction", [])[:3]),
            }
        )
    key = variant["key"]
    if not key.startswith(key_prefix(family)):
        key = key_prefix(family) + key
    return {
        "index": variant["index"],
        "key": key,
        "title": variant.get("title"),
        "environment": variant["world"]["environment_key"],
        "surface": variant["ground"].get("lightness_class", "auto"),
        "camera": variant["camera"]["view"],
        "element_map": element_map,
        "structure_map": variant.get("structure_map", {}),
        # world / world_category / setting / dressing are v1 fields: in v2 the environment
        # registry owns them, and repeating them here only invites the two to drift apart.
        "answer_preservation": variant.get("answer_preservation", ""),
        "distinct_from": variant.get("distinct_from", ""),
        "design_ref": f"designs/{family}.json#{variant['index']}",
    }


def build_card(design: dict[str, Any], v1: dict[str, Any], catalogue: dict[str, Any]) -> dict[str, Any]:
    """Compose a v2 card from a design file and the family's v1 card."""
    card: dict[str, Any] = {"schema": CARD_SCHEMA_V2}
    for name in CARRY_OVER:
        if name in v1:
            card[name] = v1[name]
    plugin = v1.get("plugin")
    card["plugin"] = plugin if isinstance(plugin, dict) else {"needed": False, "name": None}
    family = design["family"]
    card["domains"] = [domain_from_variant(v, family, catalogue) for v in design["variants"]]
    card["provenance"] = {
        "converter": "designs_to_cards/1",
        "design": f"designs/{family}.json",
        "v1_card": f"configs/bench500/families/{family}.json",
    }
    return card


def main() -> None:
    """Convert every design file present into a v2 card."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--designs", type=Path, required=True)
    ap.add_argument("--v1-cards", type=Path, required=True)
    ap.add_argument("--objects", type=Path, required=True, help="configs/bench500/objects")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    catalogue = {}
    for path in sorted(args.objects.glob("*.json")):
        entry = json.loads(path.read_text())
        catalogue[entry["key"]] = entry

    args.out.mkdir(parents=True, exist_ok=True)
    written, skipped = [], []
    for path in sorted(args.designs.glob("*.json")):
        design = json.loads(path.read_text())
        family = design["family"]
        v1_path = args.v1_cards / f"{family}.json"
        if not v1_path.exists():
            skipped.append({"family": family, "reason": "no v1 card"})
            continue
        card = build_card(design, json.loads(v1_path.read_text()), catalogue)
        (args.out / f"{family}.json").write_text(json.dumps(card, indent=1) + "\n")
        written.append(family)
    logger.info("wrote %d cards to %s (%d skipped)", len(written), args.out, len(skipped))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"written": written, "skipped": skipped}, indent=1) + "\n")


if __name__ == "__main__":
    main()
