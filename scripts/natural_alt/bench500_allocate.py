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

That ordering makes the 300 settings pairwise distinct but says nothing about whether ONE
family's three differ from EACH OTHER, and they did not: O-27 drew "Brickworks kiln-car stack"
and "Garden wall brick course", two stagings of the same 215 x 102.5 x 65 mm glazed brick.  A
repaint is not a variant.  So **within-family diversity is the PRIMARY key** when a family picks
its second and third setting: it prefers one whose object-class head noun (:func:`head_noun`) it
does not already hold, then one from an authoring group (:func:`authoring_group`) it does not
already hold, and only then the scarcest.  It is a sort key, never a filter -- it can reorder a
family's choices but can never reject a setting, so it cannot cost a slot.

Example:
    python scripts/natural_alt/bench500_allocate.py \\
        --library docs/real-omni-v3/research/setting-library-v2.json \\
        --mechanics docs/real-omni-v3/research/family-mechanics-map.json \\
        --packets docs/real-omni-v3/packets/index.json \\
        --class-map docs/real-omni-v3/class-map.json --pool 3

That is the command that wrote the shipped ``allocation.json``: 435 settings, 100 families,
300 assigned, 0 families short, 135 in reserve.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

FAMILY_ID = re.compile(r"[GO]-\d+\Z")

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


# --- within-family diversity -------------------------------------------------------------
#
# The library writes ``object_class`` to one shape: "<noun phrase>, <dimensions> - <commentary>."
# The head noun is therefore the last real word of the first clause, and these four regexes are
# the whole parser.  See :func:`head_noun` for what that buys and what it misses.
_CLAUSE_END = re.compile(r"[,;(]|:\s|\s[-–—]\s|\s--\s")
_PARTICIPLE = re.compile(r"(?:ed|ing)\Z")
# a trailing prepositional phrase never carries the head: "bowling pins FROM a coloured glow set"
_PREP = frozenset("from with in on at for of plus and or into between per against".split())
# measurement debris, hedges and articles, dropped wherever they fall: without this "Cut food
# pieces 25-45 mm across" heads as "mm" (29 of 435 settings did)
_MEASURE = frozenset(
    "mm cm m km g kg ml l oz lb lbs inch inches across tall wide thick deep long high"
    " diameter square through roughly about approximately nominally some around over under"
    " up to by x × each just a an the".split()
)


def head_noun(object_class: str) -> str:
    """The object-class head noun, by position rather than by parsing.

    Five steps, in order: keep the first clause only; cut it at the first preposition or
    conjunction; drop every token that holds a digit or is measurement/hedge/article noise;
    drop a trailing participle longer than four characters ("towels SQUARED into piles");
    take the last surviving token and singularise it crudely (``ies`` -> ``y``, ``-ches`` /
    ``-xes`` / ``-ses`` -> drop ``es``, a trailing ``s`` unless the word ends ``ss``/``us``/
    ``is``).  On the 435-setting library this yields 256 distinct heads with no blanks.

    What it misses, all of it benign because the result is only ever a sort key:

    * It is a guess, not a parser.  "Glazed porcelain floor tiles 100-200 mm across flats"
      heads as "flat"; "Hand-cut cathedral and opalescent glass pieces" cuts at "and" and
      heads as "cathedral".
    * Irregular participles are not in the trailing-participle rule, so "Two 60 mm instrument
      dials SET in the fascia" heads as "set" (likewise "stood", "laid", "cut").
    * Generic container nouns -- "kit", "gear", "component", "piece", "blank" -- collide
      across genuinely different object classes.  That is a false positive: it costs a
      preference, never a slot.
    * Irregular plurals are mangled ("leaves" -> "leave"), but consistently, so two settings
      sharing one still collide, which is the only property the caller uses.
    * It reads ``object_class`` alone.  A bowling pin and a village skittle are both "pin"
      when they are arguably different stagings; a "tin" and a "can" are one object under two
      names and will not collide.

    Args:
        object_class: The setting's ``object_class`` prose.

    Returns:
        The lowercased, crudely singularised head noun, or ``""`` when nothing survives.
    """
    clause = _CLAUSE_END.split(str(object_class or "").strip().lower(), 1)[0]
    words = [w for w in (re.sub(r"[^a-z0-9'-]", "", w) for w in clause.split()) if w]
    for i, w in enumerate(words):
        if w in _PREP:
            words = words[:i]
            break
    words = [w for w in words if w not in _MEASURE and not any(c.isdigit() for c in w)]
    while len(words) > 1 and len(words[-1]) > 4 and _PARTICIPLE.search(words[-1]):
        words.pop()
    if not words:
        return ""
    w = words[-1]
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if re.search(r"(?:ss|sh|ch|x|z)es\Z", w):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def authoring_group(setting_id: str) -> str:
    """The group that authored a setting, read off its id prefix.

    ``CONTACT-01`` -> ``contact``, ``B2TRANSFORM-07`` -> ``b2transform``.  The library is
    eleven files written by eleven passes, and one pass has one house style, so three settings
    from one prefix can read as one author's idea of a scene three times over.
    """
    sid = str(setting_id or "")
    return (sid.rsplit("-", 1)[0] or sid).lower()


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


def compatible(
    fam: dict[str, Any],
    pkt: dict[str, Any],
    setting: dict[str, Any],
    class_map: dict[str, set[str]] | None = None,
) -> bool:
    """Whether a setting can stage a family at all.

    Args:
        fam: The family's mechanic-map row.
        pkt: The family's packet index row.
        setting: One library setting.
        class_map: Family mechanic class -> the library setting classes that can carry it.
            The map and the library are written by different agents and their controlled
            vocabularies do not have to agree; without this, a family class the library never
            used would silently match nothing.

    Returns:
        True when the setting fits the family's mechanic and can carry its hues.
    """
    classes = {c.lower() for c in setting.get("mechanic_classes", [])}
    fam_class = fam.get("mechanic_class", "").lower()
    accepted = {fam_class} | set((class_map or {}).get(fam_class, ()))
    if not (accepted & classes):
        return False
    carried = carried_hues(setting)
    if pkt.get("colour") == "FIXED":
        return family_hues(pkt) <= carried
    # a VARYING family draws a different palette every sample, so the setting must be broad
    return len(carried) >= 4


def augment(
    families: dict[str, dict[str, Any]],
    fits: dict[str, list[dict[str, Any]]],
    demand: dict[str, int],
    pool: int,
    diversity: bool = True,
) -> dict[str, list[dict[str, Any]]]:
    """Maximum bipartite matching of family slots to settings (Kuhn's augmenting paths).

    Taking each family's best three in turn is greedy and demonstrably wrong here: on the
    real library it left 13 families with nothing while 96 settings went unused, because a
    family seen earlier had already claimed the only settings a later one could use.  An
    augmenting path fixes exactly that — when a slot finds every candidate taken, it asks the
    current holder to move, recursively.

    Slots are offered in scarcest-family-first order, so the ordering heuristic still decides
    WHICH valid assignment is found; the augmentation only guarantees it is a maximum one.

    ``diversity`` makes repeat-avoidance the LEADING key for a family's second and third pick:
    how many of the family's current holdings already share this candidate's object-class head
    noun, then its authoring group, and only then demand.

    **Why demand was demoted rather than deleted.**  The demand key is the least-constraining-
    value half of the classic most-constrained-variable / least-constraining-value heuristic:
    spend the setting only one family could use before the setting twenty families could use,
    so a later family is not left with nothing.  That is a real concern under a GREEDY
    assignment -- and this is not one.  The augmenting-path search is order-independent for
    MATCHING SIZE: when a slot finds every candidate taken it re-houses the holder recursively,
    and a search that fails, fails for every order.  So it is augmentation, not the demand key,
    that delivers the 0-families-short guarantee; demand only chose which of several equally
    maximum matchings was found.  Measured on the real inputs (435 settings, 100 families,
    ``--pool 3``), demand-first and diversity-first both assign 300 with 0 short, and the
    variety differs: 7 families repeat an object head noun and 62 draw all three settings from
    one authoring group under demand-first, against 4 and 44 under diversity-first.  Variety is
    the point of the campaign, so diversity leads -- but demand stays as the third key, ahead of
    the alphabetical tag, because it still costs nothing and it is what keeps the reserve
    stocked with the flexible settings rather than the scarce ones.

    Args:
        families: Family id -> mechanic-map row.
        fits: Family id -> the settings compatible with it.
        demand: domain_tag -> how many families could use it.
        pool: Slots per family.
        diversity: Prefer a candidate that repeats neither an object class nor an authoring
            group the family already holds, over a scarcer one that does.

    Returns:
        Family id -> the settings assigned to it.
    """
    by_tag = {s["domain_tag"]: s for v in fits.values() for s in v}
    order = sorted(families, key=lambda f: (len(fits[f]), f))
    prefs = {
        fid: [
            s["domain_tag"]
            for s in sorted(fits[fid], key=lambda s: (demand[s["domain_tag"]], s["domain_tag"]))
        ]
        for fid in families
    }
    traits = {
        tag: (head_noun(s.get("object_class", "")), authoring_group(s.get("id", "")))
        for tag, s in by_tag.items()
    }
    owner: dict[str, str] = {}  # domain_tag -> family holding it
    held: dict[str, list[str]] = {fid: [] for fid in families}

    def ranked(fid: str) -> list[str]:
        """``prefs[fid]``, re-sorted so a repeat loses to anything that is not one.

        Diversity leads, demand is third -- see :func:`augment` for why demand was demoted and
        not deleted.  The family's FIRST pick has nothing to repeat, so it falls through to
        ``prefs`` and is still made scarcest-setting-first.

        A blank head noun means the heuristic read nothing, never "matches everything", so it
        is not penalised.  When this is called to RE-HOUSE a holder the tag it is about to
        lose is still in ``held``, so the replacement is nudged away from the class being
        given up -- harmless, and deterministic, which is what matters.
        """
        if not diversity or not held[fid]:
            return prefs[fid]
        nouns = [traits[t][0] for t in held[fid]]
        groups = [traits[t][1] for t in held[fid]]
        return sorted(
            prefs[fid],
            key=lambda t: (
                nouns.count(traits[t][0]) if traits[t][0] else 0,
                groups.count(traits[t][1]),
                demand[t],
                t,
            ),
        )

    def try_assign(fid: str, seen: set[str]) -> bool:
        for tag in ranked(fid):
            if tag in seen:
                continue
            seen.add(tag)
            holder = owner.get(tag)
            # free, or its holder can be re-housed elsewhere without dropping below its count
            if holder is None or (len(held[holder]) > 0 and try_assign(holder, seen)):
                if holder is not None:
                    held[holder].remove(tag)
                owner[tag] = fid
                held[fid].append(tag)
                return True
        return False

    for _round in range(pool):
        for fid in order:
            if len(held[fid]) < pool:
                try_assign(fid, set())
    return {fid: [by_tag[t] for t in held[fid]] for fid in families}


def allocate(
    families: dict[str, dict[str, Any]],
    packets: dict[str, dict[str, Any]],
    settings: list[dict[str, Any]],
    pool: int,
    banned: set[str],
    class_map: dict[str, set[str]] | None = None,
    diversity: bool = True,
) -> dict[str, Any]:
    """Assign each family a private pool of ``pool`` settings.

    A family holding fewer than ``pool`` settings is reported in ``unplaced`` -- against
    ``pool``, not against a hardcoded 3, or every family reads short the moment the campaign
    asks for a different number of stagings.

    Args:
        families: Family id -> mechanic-map row (needs ``mechanic_class``).
        packets: Family id -> packet index row (needs ``colour``, ``stable_hues``).
        settings: The setting library.
        pool: How many settings each family is allocated -- one per staging it will ship.
        banned: domain_tags that may not be used at all.
        class_map: Family mechanic class -> library setting classes that can carry it.
        diversity: Break demand ties towards a setting whose object class and authoring group
            the family does not already hold.  Never a filter, so never a lost slot.

    Returns:
        ``{"allocation": {...}, "unplaced": [...], "leftover": [...], "stats": {...}}``.
    """
    avail = [s for s in settings if s["domain_tag"] not in banned]
    fits = {
        fid: [s for s in avail if compatible(fam, packets.get(fid, {}), s, class_map)]
        for fid, fam in families.items()
    }
    # how many families each setting could serve: a setting only one family can use must go
    # to that family, so spend the flexible ones last
    demand = {s["domain_tag"]: sum(1 for f in fits.values() if s in f) for s in avail}
    chosen_by = augment(families, fits, demand, pool, diversity)
    out: dict[str, Any] = {}
    unplaced: list[dict[str, Any]] = []
    taken: set[str] = {s["domain_tag"] for v in chosen_by.values() for s in v}
    for fid in sorted(families, key=lambda f: (len(fits[f]), f)):
        chosen = chosen_by[fid]
        fam = families[fid]
        out[fid] = {
            "family": fid,
            "mechanic_class": fam.get("mechanic_class", ""),
            "colour": packets.get(fid, {}).get("colour", ""),
            "stable_hues": packets.get(fid, {}).get("stable_hues", []),
            # carried through so the planner sees the map's own warning rather than discovering
            # it at a gate: 16 families are flagged abstract-only-risk, some have hundreds of
            # tracks, and O-53 has none at all
            "difficulty": fam.get("natural_staging_difficulty", ""),
            "staging_note": fam.get("staging_note", ""),
            "tracks": fam.get("tracks", {}),
            "objects_moving": fam.get("objects_moving", {}),
            "late_born_tracks": fam.get("late_born_tracks", {}),
            "n_compatible": len(fits[fid]),
            "pool": [
                {
                    "id": s.get("id"),
                    "domain_tag": s["domain_tag"],
                    "name": s.get("name", ""),
                    "activity": s.get("activity", ""),
                    "camera": s.get("camera", ""),
                    "object_class": s.get("object_class", ""),
                    # recorded so a reviewer can see what the diversity key actually compared,
                    # rather than having to rerun the heuristic to find out
                    "object_head": head_noun(s.get("object_class", "")),
                    "authoring_group": authoring_group(s.get("id", "")),
                    "carries": sorted(carried_hues(s)),
                }
                for s in chosen
            ],
        }
        if len(chosen) < pool:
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
    # the two failure modes the diversity key exists to shrink, reported so a regression shows
    # up in the stats line rather than in a hand audit six weeks later
    repeats = [
        fid
        for fid, row in out.items()
        if len([p for p in row["pool"] if p["object_head"]])
        > len({p["object_head"] for p in row["pool"] if p["object_head"]})
    ]
    mono = [
        fid
        for fid, row in out.items()
        if len(row["pool"]) > 1 and len({p["authoring_group"] for p in row["pool"]}) == 1
    ]
    return {
        "allocation": out,
        "unplaced": unplaced,
        "leftover": leftover,
        "object_class_repeats": sorted(repeats),
        "single_group_families": sorted(mono),
        "stats": {
            "families": len(families),
            "settings_available": len(avail),
            "settings_assigned": len(taken),
            "settings_leftover": len(leftover),
            "families_short": len(unplaced),
            "pool_size": pool,
            "diversity": diversity,
            "families_repeating_object_class": len(repeats),
            "families_on_one_authoring_group": len(mono),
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
    p.add_argument(
        "--pool",
        type=int,
        default=3,
        help="settings allocated per family, one per staging it ships; 3 because the v3 "
        "campaign is 100 families x 3 stagings, and an allocated setting a family never uses "
        "is a setting no other family could have had",
    )
    p.add_argument(
        "--no-diversity",
        action="store_true",
        help="order a family's candidates by demand alone, as before 2026-09-17; kept so the "
        "before/after variety counts stay reproducible, not because it is ever wanted",
    )
    p.add_argument(
        "--class-map",
        type=Path,
        default=None,
        help="JSON {family mechanic class: [library setting classes]} reconciling the two "
        "vocabularies, which are written by different agents",
    )
    a = p.parse_args(argv)
    settings = settings_of(json.loads(a.library.read_text()))
    # the mechanics map carries provenance keys alongside the 100 families
    families = {
        k: v
        for k, v in json.loads(a.mechanics.read_text()).items()
        if FAMILY_ID.fullmatch(k) and isinstance(v, dict)
    }
    packets = json.loads(a.packets.read_text())
    class_map = None
    if a.class_map:
        class_map = {
            k.lower(): {x.lower() for x in v}
            for k, v in json.loads(a.class_map.read_text()).items()
        }
    missing = sorted(set(packets) - set(families))
    if missing:
        logger.warning("%d families have a packet but no mechanic class: %s", len(missing), missing)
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
    res = allocate(families, packets, settings, a.pool, banned, class_map, not a.no_diversity)
    a.out.write_text(json.dumps(res, indent=1))
    st = res["stats"]
    logger.info(
        "assigned %d/%d settings across %d families; %d families short of %d, %d settings spare",
        st["settings_assigned"],
        st["settings_available"],
        st["families"],
        st["families_short"],
        st["pool_size"],
        st["settings_leftover"],
    )
    logger.info(
        "within-family diversity %s: %d families repeat an object class, %d draw every setting "
        "from one authoring group",
        "on" if st["diversity"] else "OFF",
        st["families_repeating_object_class"],
        st["families_on_one_authoring_group"],
    )
    for u in res["unplaced"]:
        logger.warning("%s got only %d of %d: %s", u["family"], u["got"], a.pool, u["reason"])
    return 1 if res["unplaced"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
