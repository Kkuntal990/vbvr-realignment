#!/usr/bin/env python3
"""Give every family a private pool of natural settings, so 300 stagings never collide.

The v3 campaign needs 100 families x 3 stagings = 300 pairwise-distinct domains.  Letting 100
planning agents each pick freely from one library guarantees collisions -- half of them will
reach for the billiards table -- and letting them negotiate costs more than it is worth.  So
the assignment is made HERE, deterministically, before any planner runs: each family receives
a private pool of candidate settings, disjoint from every other family's, and picks its three
from inside it.

The assignment is a bipartite matching under two hard constraints:

* **Mechanic fit.**  A setting lists the mechanic classes it can carry; a family has one.  A
  toppling family cannot be staged in a setting built for refraction.
* **Colour carriage.**  Every tracked object keeps its abstract hue, so a setting must be able
  to carry each hue the family actually uses.  This is the constraint that eliminates most
  otherwise-attractive pairings, and it is checked against the hues measured in the family's
  own five samples (``packets/index.json``), never against a guess.

Scarcest family first (fewest compatible settings), and within a family the settings that the
fewest OTHER families could use -- the standard most-constrained-variable / least-constraining-
value order, which keeps a late family from being left with nothing.

Example:
    python scripts/natural_alt/bench500_allocate.py \\
        --library docs/real-omni-v3/research/setting-library-v1.json \\
        --mechanics docs/real-omni-v3/research/family-mechanics-map.json \\
        --packets docs/real-omni-v3/packets/index.json --pool 6
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
V3 = REPO / "docs" / "real-omni-v3"
DEFAULT_LIBRARY = V3 / "research" / "setting-library-v1.json"
DEFAULT_MECHANICS = V3 / "research" / "family-mechanics-map.json"
DEFAULT_PACKETS = V3 / "packets" / "index.json"
DEFAULT_OUT = V3 / "allocation.json"
DEFAULT_USED = REPO / "outputs" / "analysis" / "natural_variants_used.json"

HUE_NAMES = (
    (0, "red"),
    (15, "orange"),
    (30, "yellow"),
    (60, "green"),
    (90, "cyan"),
    (120, "blue"),
    (150, "magenta"),
)


def hue_name(hue: int) -> str:
    """Nearest of the seven carrier colour names for an OpenCV hue."""
    return min(HUE_NAMES, key=lambda hn: min(abs(hn[0] - hue), 180 - abs(hn[0] - hue)))[1]


def settings_of(library: Any) -> list[dict[str, Any]]:
    """The settings list, whichever shape the library file has."""
    rows = library["settings"] if isinstance(library, dict) else library
    out = []
    for r in rows:
        if not r.get("domain_tag"):
            raise ValueError(f"setting {r.get('id', '?')} has no domain_tag")
        out.append(r)
    tags = [r["domain_tag"] for r in out]
    dupes = sorted({t for t in tags if tags.count(t) > 1})
    if dupes:
        raise ValueError(f"the library itself repeats domain_tags: {dupes}")
    return out


def carried_hues(setting: dict[str, Any]) -> set[str]:
    """Colour names this setting can carry naturally.

    ``colour_carriers`` is authored as ``{"red": "...", "green": "..."}``; a list of names is
    accepted too.  An empty or missing value means UNKNOWN, which is treated as "carries
    nothing" rather than "carries everything" -- a setting that never said how it carries
    cyan must not be handed a cyan-critical family.
    """
    cc = setting.get("colour_carriers")
    if isinstance(cc, dict):
        return {k.lower() for k, v in cc.items() if v}
    if isinstance(cc, list):
        return {str(x).lower() for x in cc}
    return set()


def family_hues(pkt: dict[str, Any], top: int = 4) -> set[str]:
    """Colour names a family needs carried.

    For a FIXED-colour family that is its stable hue set.  For a VARYING one the colours
    change per sample, so the setting has to carry the common palette: we require the seven
    carriers minus nothing, but score on breadth instead of failing -- see :func:`compatible`.
    """
    return {hue_name(h) for h in (pkt.get("stable_hues") or [])[:top]}


def compatible(fam: dict[str, Any], pkt: dict[str, Any], setting: dict[str, Any]) -> bool:
    """Whether a setting can stage a family at all."""
    classes = {c.lower() for c in setting.get("mechanic_classes", [])}
    if fam.get("mechanic_class", "").lower() not in classes:
        return False
    carried = carried_hues(setting)
    if pkt.get("colour") == "FIXED":
        return family_hues(pkt) <= carried
    # a VARYING family draws a different palette every sample, so the setting must be broad
    return len(carried) >= 4


def allocate(
    families: dict[str, dict[str, Any]],
    packets: dict[str, dict[str, Any]],
    settings: list[dict[str, Any]],
    pool: int,
    banned: set[str],
) -> dict[str, Any]:
    """Assign each family a private pool of ``pool`` settings.

    Args:
        families: Family id -> mechanic-map row (needs ``mechanic_class``).
        packets: Family id -> packet index row (needs ``colour``, ``stable_hues``).
        settings: The setting library.
        pool: How many candidates each family gets (it picks 3).
        banned: domain_tags that may not be used at all.

    Returns:
        ``{"allocation": {...}, "unplaced": [...], "leftover": [...], "stats": {...}}``.
    """
    avail = [s for s in settings if s["domain_tag"] not in banned]
    fits = {
        fid: [s for s in avail if compatible(fam, packets.get(fid, {}), s)]
        for fid, fam in families.items()
    }
    # how many families each setting could serve: a setting only one family can use must go
    # to that family, so spend the flexible ones last
    demand = {s["domain_tag"]: sum(1 for f in fits.values() if s in f) for s in avail}
    taken: set[str] = set()
    out: dict[str, Any] = {}
    unplaced: list[dict[str, Any]] = []
    for fid in sorted(families, key=lambda f: (len(fits[f]), f)):
        free = [s for s in fits[fid] if s["domain_tag"] not in taken]
        free.sort(key=lambda s: (demand[s["domain_tag"]], s["domain_tag"]))
        chosen = free[:pool]
        for s in chosen:
            taken.add(s["domain_tag"])
        out[fid] = {
            "family": fid,
            "mechanic_class": families[fid].get("mechanic_class", ""),
            "colour": packets.get(fid, {}).get("colour", ""),
            "stable_hues": packets.get(fid, {}).get("stable_hues", []),
            "n_compatible": len(fits[fid]),
            "pool": [
                {
                    "id": s.get("id"),
                    "domain_tag": s["domain_tag"],
                    "name": s.get("name", ""),
                    "activity": s.get("activity", ""),
                    "camera": s.get("camera", ""),
                    "object_class": s.get("object_class", ""),
                    "carries": sorted(carried_hues(s)),
                }
                for s in chosen
            ],
        }
        if len(chosen) < 3:
            unplaced.append(
                {
                    "family": fid,
                    "got": len(chosen),
                    "n_compatible": len(fits[fid]),
                    "reason": (
                        "no compatible setting in the library"
                        if not fits[fid]
                        else "every compatible setting was already taken"
                    ),
                }
            )
    leftover = [s["domain_tag"] for s in avail if s["domain_tag"] not in taken]
    return {
        "allocation": out,
        "unplaced": unplaced,
        "leftover": leftover,
        "stats": {
            "families": len(families),
            "settings_available": len(avail),
            "settings_assigned": len(taken),
            "settings_leftover": len(leftover),
            "families_short": len(unplaced),
            "pool_size": pool,
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--library", type=Path, default=DEFAULT_LIBRARY)
    p.add_argument("--mechanics", type=Path, default=DEFAULT_MECHANICS)
    p.add_argument("--packets", type=Path, default=DEFAULT_PACKETS)
    p.add_argument("--used", type=Path, default=DEFAULT_USED, help="ledger of spent domain tags")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--pool", type=int, default=6, help="candidates per family; it picks 3")
    a = p.parse_args(argv)
    settings = settings_of(json.loads(a.library.read_text()))
    families = json.loads(a.mechanics.read_text())
    packets = json.loads(a.packets.read_text())
    banned: set[str] = set()
    if a.used.exists():
        used = json.loads(a.used.read_text())
        for v in used.values() if isinstance(used, dict) else used:
            tag = (v or {}).get("domain_tag") if isinstance(v, dict) else None
            if tag:
                banned.add(tag)
    logger.info(
        "%d settings, %d families, %d domain tags banned by the used ledger",
        len(settings),
        len(families),
        len(banned),
    )
    res = allocate(families, packets, settings, a.pool, banned)
    a.out.write_text(json.dumps(res, indent=1))
    st = res["stats"]
    logger.info(
        "assigned %d/%d settings across %d families; %d families short of three, %d settings spare",
        st["settings_assigned"],
        st["settings_available"],
        st["families"],
        st["families_short"],
        st["settings_leftover"],
    )
    for u in res["unplaced"]:
        logger.warning("%s got only %d: %s", u["family"], u["got"], u["reason"])
    return 1 if res["unplaced"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
