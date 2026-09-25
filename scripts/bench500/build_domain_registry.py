#!/usr/bin/env python3
"""Build the permanent natural-domain registry and its human-readable twin.

Every natural domain ever chosen for a VBVR-Bench family is recorded once, so a future run can
refuse a near-duplicate mechanically instead of rediscovering it. Two outputs:

* ``configs/bench500/domain_registry.json`` (schema ``bench500-domain-registry/v1``): one row per
  domain — this run's 500 from the family cards plus every entry of the prior-route ledger — with
  a normalised concept key for duplicate checks.
* ``docs/bench500-natural-domains.md``: per family, the task and a table of its five domains
  (world, category, camera, ground, what each answer-bearing element becomes, why the dynamics are
  physically possible there).

Example:
    python scripts/bench500/build_domain_registry.py \
        --cards configs/bench500/families \
        --ledger outputs/bench500-blender/ledger/used_domains_before_bench500.json
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

STOPWORDS = frozenset(
    "a an the with and of in on at for to by from under over its into onto as or small large "
    "night day indoor outdoor hidden motorised motorized".split()
)


def concept_key(world: str) -> str:
    """Normalise a world description to a sorted set of content words.

    Args:
        world: Free-text world name.

    Returns:
        Space-joined sorted content words, used to spot paraphrased duplicates.
    """
    words = re.sub(r"[^a-z ]", " ", world.lower()).split()
    return " ".join(sorted({w for w in words if w not in STOPWORDS and len(w) > 3}))


def card_rows(card: dict[str, Any], source: str) -> list[dict[str, Any]]:
    """Flatten a family card's five domains into registry rows.

    Args:
        card: A ``bench500-card/v1`` document.
        source: Path of the card, recorded for provenance.

    Returns:
        One row per domain.
    """
    elements = {e["id"]: e for e in card.get("elements", [])}
    rows = []
    for dom in sorted(card["domains"], key=lambda d: d["index"]):
        maps = []
        for m in dom.get("element_map", []):
            el = elements.get(m.get("element"), {})
            if el.get("answer_bearing"):
                maps.append(f"{el.get('abstract', m.get('element'))} -> {m.get('description', '')}")
        rows.append(
            {
                "route": "bench500-blender",
                "family": card["family"],
                "split": card.get("split"),
                "index": dom["index"],
                "key": dom["key"],
                "world": dom["world"],
                "world_category": dom.get("world_category"),
                "setting": dom.get("setting"),
                "camera": dom.get("camera"),
                "lighting": (dom.get("lighting") or {}).get("mood"),
                "ground": (dom.get("ground") or {}).get("description"),
                "answer_elements": maps,
                "affordance": dom.get("affordance"),
                "concept_key": concept_key(dom["world"]),
                "source": source,
            }
        )
    return rows


def ledger_rows(ledger: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert prior-route ledger entries into registry rows.

    Args:
        ledger: Entries from ``used_domains_before_bench500.json``.

    Returns:
        Registry rows marked with their original route.
    """
    rows = []
    for e in ledger:
        world = e.get("scene") or e.get("domain_tag") or str(e.get("key", "")).replace("_", " ")
        rows.append(
            {
                "route": e.get("route"),
                "family": e.get("family"),
                "key": e.get("key"),
                "world": world,
                "concept_key": concept_key(world),
                "source": e.get("source"),
            }
        )
    return rows


def markdown(cards: list[dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    """Render the human-readable registry.

    Args:
        cards: All family cards, sorted by family.
        rows: This run's registry rows.

    Returns:
        Markdown text.
    """
    cats = Counter(r["world_category"] for r in rows)
    cams = Counter(r["camera"] for r in rows)
    out = [
        "# Bench500 natural domains — Blender route",
        "",
        "Five natural re-stagings per VBVR-Bench family (100 families, 500 domains), chosen on "
        "2026-09-15 for the Blender-only 500 × 5 run on branch `bench500-blender`. The domain "
        "index is the render seed. Machine-readable twin: `configs/bench500/domain_registry.json`, "
        "which also carries every domain used by earlier routes; check a new idea against its "
        "`concept_key` before using it. Cards: `configs/bench500/families/<F>.json`.",
        "",
        "| category | domains |",
        "|---|---:|",
        *[f"| {k} | {v} |" for k, v in cats.most_common()],
        "",
        "Cameras: " + ", ".join(f"{k} {v}" for k, v in cams.most_common()) + ".",
        "",
    ]
    by_family: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_family.setdefault(r["family"], []).append(r)
    for card in cards:
        fam = card["family"]
        out += [
            f"## {fam} — {card.get('split', '')}",
            "",
            card.get("task", ""),
            "",
            "| # | world | category | camera | ground | answer elements become |",
            "|---:|---|---|---|---|---|",
        ]
        for r in by_family.get(fam, []):
            elems = "; ".join(r["answer_elements"]) or "—"
            out.append(
                f"| {r['index']} | {r['world']} | {r['world_category']} | {r['camera']} | "
                f"{(r['ground'] or '').replace('|', '/')} | {elems.replace('|', '/')} |"
            )
        out.append("")
    return "\n".join(out) + "\n"


def main() -> None:
    """Write the registry JSON and markdown."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", type=Path, default=Path("configs/bench500/families"))
    ap.add_argument(
        "--ledger",
        type=Path,
        default=Path("outputs/bench500-blender/ledger/used_domains_before_bench500.json"),
    )
    ap.add_argument("--json-out", type=Path, default=Path("configs/bench500/domain_registry.json"))
    ap.add_argument("--md-out", type=Path, default=Path("docs/bench500-natural-domains.md"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    cards = [json.loads(p.read_text()) for p in sorted(args.cards.glob("*.json"))]
    cards.sort(key=lambda c: (c["family"][0], int(c["family"].split("-")[1])))
    rows = [r for c in cards for r in card_rows(c, f"configs/bench500/families/{c['family']}.json")]
    prior = ledger_rows(json.loads(args.ledger.read_text())) if args.ledger.exists() else []
    dup = Counter(r["concept_key"] for r in rows)
    registry = {
        "schema": "bench500-domain-registry/v1",
        "families": len(cards),
        "domains": len(rows),
        "prior_route_entries": len(prior),
        "repeated_concept_keys": {k: v for k, v in dup.items() if v > 1},
        "rows": rows + prior,
    }
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(registry, indent=1, ensure_ascii=False) + "\n")
    args.md_out.parent.mkdir(parents=True, exist_ok=True)
    args.md_out.write_text(markdown(cards, rows))
    logger.info(
        "%d families, %d domains, %d prior entries, %d repeated concept keys -> %s, %s",
        len(cards),
        len(rows),
        len(prior),
        len(registry["repeated_concept_keys"]),
        args.json_out,
        args.md_out,
    )


if __name__ == "__main__":
    main()
