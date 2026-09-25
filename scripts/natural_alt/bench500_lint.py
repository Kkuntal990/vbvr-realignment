#!/usr/bin/env python3
"""Enforce scene diversity and object detail on the 300 v3 stagings, before any API spend.

The previous campaign's anti-repetition control was a string-identity check on the setting's
NAME.  One hundred uniquely-worded names for the same indoor inspection bench passed it, and
the measured result was 79% of scenes on a table/desk/board, 86% in a drafting or craft studio,
zero outdoor scenes, and object descriptions that were 8.5% preservation tokens against 0.7%
descriptive ones (``docs/real-omni-v3/research/prior-campaign-diagnosis.md``).

So this linter never checks a name.  It checks the SCENE: which surface noun the staging sits
on, which environment archetype it belongs to, whether the object is a named subtype with
construction features and use marks, whether the light has a direction, and what share of the
corpus any one material or head noun has taken.  Every threshold below is the measured prior
value with a target set against it; each rule cites the count it was drawn from.

Levels: ``ERROR`` blocks the run, ``WARN`` is reported and counted.

Example:
    python scripts/natural_alt/bench500_lint.py \\
        --registry outputs/analysis/natural_variants_v3.json
    python scripts/natural_alt/bench500_lint.py --ideation docs/real-omni-v3/ideation
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import generic_theme as GT  # noqa: E402

logger = logging.getLogger(__name__)

REPO = SCRIPT_DIR.parents[1]

# --- the prior campaign's signature: any one of these re-creates the rejected look ----------
BANNED = {
    "drafting": 86,
    "desk lamp": 70,
    "coffee mug": 41,
    "blueprint": 35,
    "metal ruler": 33,
    "yellow pencil": 48,
    "potted plant": 14,
    "cutting mat": 10,
    "craft table": 22,
    "crafting table": 22,
    "craft room": 22,
    "art studio": 18,
    "studio desk": 18,
    "whiteboard": 8,
    "dry-erase": 8,
    "inspection tray": 6,
    "sorting tray": 6,
    "parts tray": 6,
    "proofing panel": 3,
    "lightbox": 3,
    "light table": 3,
    "tool cabinet": 31,
    "ventilation cabinet": 31,
    "sample rack": 17,
    "showroom": 7,
}
# banned as a TREATMENT whatever the noun: 75/201 delivered realised the answer as light
BANNED_TREATMENT = (
    "projected",
    "projection",
    "ar overlay",
    "augmented reality",
    "status lighting",
    "holograph",
)
# 92/100 of the prior catalog described its objects this way -- "flat diagrams in real materials"
BANNED_CONSTRUCTION = ("printed decal", "flush printed", "flat printed", "printed graphic")

# --- caps, as measured shares of the corpus -------------------------------------------------
CAP_ONE = (
    "workbench",
    "workshop",
    "laboratory bench",
    "inspection station",
    "packing counter",
    "calibration panel",
    "demonstration plinth",
    "assembly board",
    "test rig",
    "control console",
    "sample lineup",
)
# table 78/201, desk 46, board 35 before; two apiece across 300 would have blocked 159 of 201
CAP_TWO_SURFACE = ("table", "desk", "board", "bench", "counter", "tray", "panel", "mat")
MATERIAL_CAP = 30  # "wooden" carried 106/201 scenes; any one material word caps here
MATERIALS = (
    "wooden",
    "wood",
    "steel",
    "stainless",
    "plastic",
    "ceramic",
    "glass",
    "concrete",
    "stone",
    "rubber",
    "brass",
    "aluminium",
    "aluminum",
    "leather",
    "linen",
    "paper",
    "cardboard",
)
FINISHES = (
    "satin",
    "gloss",
    "glossy",
    "matte",
    "glazed",
    "unglazed",
    "anodised",
    "anodized",
    "brushed",
    "translucent",
    "lacquered",
    "waxed",
    "oiled",
    "powder-coated",
    "enamelled",
    "enameled",
    "polished",
    "weathered",
    "patinated",
)

# --- archetype quotas: the axes the prior campaign scored zero on ---------------------------
ARCHETYPES: dict[str, tuple[tuple[str, ...], int]] = {
    "outdoor": (
        (
            "outdoor",
            "outdoors",
            "garden",
            "yard",
            "field",
            "park",
            "beach",
            "terrace",
            "patio",
            "orchard",
            "roadside",
            "riverbank",
            "allotment",
            "courtyard",
            "daylight outside",
            "meadow",
            "poolside",
            "harbour",
            "harbor",
            "campsite",
            "greenhouse",
        ),
        40,
    ),  # fmt: skip
    "domestic_food": (
        (
            "kitchen",
            "pantry",
            "dining",
            "bakery",
            "cafe",
            "café",
            "pastry",
            "larder",
            "hearth",
            "living room",
            "bathroom",
            "laundry",
            "nursery",
            "picnic",
            "canteen",
            "creamery",
        ),
        30,
    ),  # fmt: skip
    "sport_play": (
        (
            "sport",
            "gym",
            "court",
            "pitch",
            "bowling",
            "billiard",
            "snooker",
            "playground",
            "arcade",
            "dojo",
            "climbing",
            "skittle",
            "croquet",
            "putting",
            "darts",
            "curling",
        ),
        20,
    ),  # fmt: skip
    "street_transport": (
        (
            "street",
            "road",
            "kerb",
            "curb",
            "garage",
            "forecourt",
            "platform",
            "railway",
            "canal",
            "dock",
            "depot",
            "car park",
            "parking",
            "sidewalk",
            "pavement",
            "quay",
        ),
        20,
    ),  # fmt: skip
    "retail_industrial": (
        (
            "warehouse",
            "shop floor",
            "retail",
            "market stall",
            "aisle",
            "foundry",
            "mill",
            "cannery",
            "loading bay",
            "packing line",
            "sorting office",
            "dairy",
            "brewery",
            "quarry",
            "sawmill",
            "print works",
        ),
        20,
    ),  # fmt: skip
}

# construction is what makes an object recognizable before texture: the design brief's list
CONSTRUCTION_WORDS = (
    "seam", "bevel", "groove", "hinge", "pip", "rivet", "chamfer", "recess", "flange", "lip",
    "rim", "ridge", "notch", "socket", "thread", "weld", "stitch", "hem", "join", "joint",
    "moulding", "molding", "knurl", "spoke", "vent", "grille", "louvre", "louver", "clasp",
    "buckle", "eyelet", "gusset", "bracket", "screw", "bolt", "pin", "lug", "tab", "slot",
    "shoulder", "collar", "taper", "roundover", "fillet", "kerf", "dovetail", "crimp",
    "embossed", "debossed", "routed", "cast", "extruded", "layered", "laminated", "wafer",
)  # fmt: skip
USE_MARK_WORDS = (
    "wear", "worn", "scuff", "scuffed", "scratch", "chip", "chipped", "dent", "dented",
    "patina", "tarnish", "stain", "fade", "faded", "polish", "rubbed", "frayed", "crease",
    "dust", "smudge", "fingerprint", "flour", "grease", "compressed", "burnish",
)  # fmt: skip
DIRECTION_WORDS = (
    "from the left", "from the right", "from above", "from behind", "overhead", "raking",
    "side light", "backlit", "window to the", "north light", "low sun", "from the front",
    "from one side", "from the far", "downward", "from a lamp",
)  # fmt: skip
POSITION_WORDS = (
    "left", "right", "top", "bottom", "corner", "edge", "behind", "beyond", "far ", "near ",
    "beside", "above", "below", "back of", "front of", "side of", "outside",
)  # fmt: skip

# RULE 9.3.1: a prop that animates is outside the frame-0 argument entirely and inflates
# changed() everywhere.  These are the words that smuggle motion into a "static" prop.
MOVING_WORDS = (
    "steam", "steaming", "dripping", "drip", "running water", "flowing", "swinging", "swaying",
    "flickering", "blinking", "spinning", "rotating", "billowing", "fluttering", "smoke",
    "smoking", "bubbling", "pouring", "splashing", "rippling", "waving", "ticking", "blowing",
)  # fmt: skip

# An open container shows the GROUND through its middle, so its tracked hue survives only as a
# rim.  gate_first wants a blob of at least 0.25x the abstract area, which a rim is not.
CONTAINER_WORDS = (
    "tray", "box", "bowl", "crate", "basket", "tin", "pot", "punnet", "carton", "jar", "cup",
    "bucket", "frame", "ring", "hoop", "loop", "dish", "pan", "tub", "caddy", "bin", "beaker",
)  # fmt: skip

TARGET_IMAGE_WORDS = (200, 400)  # researched: ~300 target, hard cap 400
DETAIL_WORDS_MAX = 55  # per element: enough for subtype, construction, material and one use mark
TARGET_VIDEO_WORDS = (0, 120)  # Google's Omni guidance is explicitly anti-detail
PROPS_RANGE = (3, 5)  # gate_first tolerates exactly one extra saturated blob
COLOUR_WORDS = (
    "red", "orange", "yellow", "green", "cyan", "blue", "magenta", "purple", "pink", "violet",
    "turquoise", "scarlet", "crimson", "amber", "lime", "teal", "indigo",
)  # fmt: skip

# A LIGHT prop is the measured danger, not a coloured one: the tracked objects are pastel, so a
# light neutral lands in the same neighbourhood of Lab space and is counted as a duplicate.
LIGHT_PROP_WORDS = (
    "kraft", "beige", "cream", "ivory", "oatmeal", "unbleached", "bleached", "linen", "hessian",
    "calico", "muslin", "sand", "sandy", "bone", "chalk", "chalky", "whitewash", "whitewashed",
    "white", "off-white", "pale", "blond", "blonde", "ecru", "buff", "putty", "stone-coloured",
    "galvanised", "galvanized", "aluminium", "aluminum", "stainless", "pewter", "chrome",
    "silver", "light grey", "light gray", "pastel", "bleach", "parchment", "manila",
)  # fmt: skip


def text_of(v: dict[str, Any]) -> str:
    """Every authored string of one staging, lowercased, for term counting."""
    bits = [
        str(v.get(k, ""))
        for k in ("scene", "setting", "ground", "lighting", "style", "motion", "motion_detail")
    ]
    bits += [str(x) for x in (v.get("props") or [])]
    for e in v.get("elements", []):
        bits += [str(e.get("real", "")), str(e.get("detail", "")), str(e.get("sprite") or "")]
    return " ".join(bits).lower()


def staging_of(v: dict[str, Any]) -> GT.Staging:
    """A Staging built straight from the spec, for rendering the prompt without the bench.

    Elements are taken as listed, so an ``each`` match that would bind to four tracks renders
    as one clause here.  The word counts are therefore a LOWER bound for such families.
    """
    return GT.Staging(
        family=str(v.get("family", "?")),
        key=str(v.get("key", "?")),
        scene=str(v.get("scene", "")),
        camera=str(v.get("camera", "")),
        ground_abstract=str(v.get("ground_abstract", "")),
        ground=str(v.get("ground", "")),
        elements=[
            GT.Element(
                str(e.get("abstract", "")),
                str(e.get("real", "")),
                None,
                str(e.get("kind", "static")),
                e.get("sprite"),
                detail=e.get("detail"),
            )
            for e in v.get("elements", [])
        ],
        motion=str(v.get("motion", "")),
        bans=str(v.get("bans") or "hands, people, labels or text"),
        setting=str(v.get("setting") or ""),
        lighting=str(v.get("lighting") or ""),
        props=tuple(v.get("props") or ()),
        style=str(v.get("style") or ""),
        motion_detail=str(v.get("motion_detail") or ""),
    )


def surface_noun(v: dict[str, Any]) -> str | None:
    """The primary surface the task sits on, from ``ground``."""
    g = str(v.get("ground", "")).lower()
    for n in CAP_TWO_SURFACE:
        if re.search(rf"\b{n}\b", g):
            return n
    return None


def archetypes_of(v: dict[str, Any]) -> set[str]:
    """Which environment archetypes this staging matches (a staging may match more than one)."""
    t = text_of(v)
    return {name for name, (words, _) in ARCHETYPES.items() if any(w in t for w in words)}


def check_one(fam: str, v: dict[str, Any]) -> list[dict[str, str]]:
    """Per-staging rules: the detail axes the prior campaign scored 0-3 out of 201 on."""
    out: list[dict[str, str]] = []

    def bad(level: str, rule: str, msg: str) -> None:
        out.append(
            {
                "family": fam,
                "key": str(v.get("key", "?")),
                "level": level,
                "rule": rule,
                "message": msg,
            }
        )

    t = text_of(v)
    for term in BANNED:
        if term in t:
            bad(
                "ERROR",
                "banned-term",
                f"{term!r} is the prior campaign's signature (seen {BANNED[term]}x)",
            )
    for term in BANNED_TREATMENT:
        if term in t:
            bad(
                "ERROR",
                "banned-treatment",
                f"{term!r}: an answer realised as light, not as an object",
            )
    for term in BANNED_CONSTRUCTION:
        if term in t:
            bad(
                "ERROR",
                "banned-construction",
                f"{term!r} is what a flat diagram in real materials is made of",
            )

    if not str(v.get("lighting") or "").strip():
        bad(
            "ERROR", "lighting-missing", "no lighting sentence (prior campaign: 1 of 201 named one)"
        )
    elif not any(d in str(v["lighting"]).lower() for d in DIRECTION_WORDS):
        bad("WARN", "lighting-direction", "lighting names no direction")

    props = list(v.get("props") or [])
    if not PROPS_RANGE[0] <= len(props) <= PROPS_RANGE[1]:
        bad("ERROR", "props-count", f"{len(props)} props; want {PROPS_RANGE[0]}-{PROPS_RANGE[1]}")
    for p in props:
        pl = str(p).lower()
        if not any(w in pl for w in POSITION_WORDS):
            bad("ERROR", "prop-position", f"prop has no stated position: {p!r}")
        # MEASURED 2026-09-17 on the G-8 smoke, and it inverts the obvious rule: a stack of
        # KRAFT PAPER was counted as a second pale-green soap bar.  Distance 28.3 in OpenCV
        # Lab against the per-pixel tolerance COLOUR_TOL_LAB = 32 that `colour_mask` applies
        # (SAME_COLOUR_LAB = 15 only groups seeds and never fired).  The bar and the paper
        # share b* exactly and differ 8 in L*; the whole separation was 19 units of a*.
        #
        # Making the prop MORE neutral makes it WORSE: a perfectly neutral grey at the bar's
        # own lightness measures 23.3 away, well inside tolerance.  The abstract's palette is
        # pastel, so most tracked objects are pale, and LIGHTNESS is the protective axis --
        # a neutral prop has to reach L* <= 31 to clear all five objects in that scene.
        light = [c for c in LIGHT_PROP_WORDS if re.search(rf"\b{c}\b", pl)]
        if light:
            bad(
                "ERROR",
                "prop-light",
                f"prop is a LIGHT neutral ({', '.join(light)}), which is the measured failure: "
                "kraft paper was counted as a second pale-green object at 28.3 Lab against a "
                f"tolerance of 32. Make it dark (deep, charcoal, weathered, oiled): {p!r}",
            )
        hit = [c for c in COLOUR_WORDS if re.search(rf"\b{c}\b", pl)]
        if hit:
            bad(
                "WARN",
                "prop-colour",
                f"prop names a saturated colour ({', '.join(hit)}): check it against every "
                f"tracked hue in all five samples, or make it dark instead: {p!r}",
            )
        if any(w in pl for w in MOVING_WORDS):
            bad(
                "ERROR",
                "prop-motion",
                f"prop implies motion, which is an extra object by every route: {p!r}",
            )

    for e in v.get("elements", []):
        # the template splices this as "Replace <abstract> with <real>, of exactly the same ..."
        # so a trailing relative clause reads as "...which do not move with a seed tray"
        if "," in str(e.get("abstract", "")):
            bad(
                "WARN",
                "abstract-comma",
                f"'abstract' has a comma clause and will splice badly into "
                f"'Replace ... with ...': {e.get('abstract')!r}",
            )

    shown = [
        e for e in v.get("elements", []) if e.get("kind", "static") not in ("annotation", "beam")
    ]
    for e in shown:
        d = str(e.get("detail") or "")
        if not d.strip():
            bad(
                "ERROR",
                "element-detail",
                f"element {e.get('abstract', '?')!r} has no detail clause",
            )
            continue
        dl = d.lower()
        # MEASURED on the G-8 smoke: a "seed tray holding compost" renders as a coloured RIM
        # around a compost-coloured middle, and gate_first wants a blob of the object's hue at
        # least a quarter of its abstract area.  An open container is the same trap however it
        # is worded.
        if any(re.search(rf"\b{c}\b", f"{e.get('real', '')} {d}".lower()) for c in CONTAINER_WORDS):
            bad(
                "WARN",
                "element-container",
                f"element {e.get('abstract', '?')!r} is an open container, which reads as a rim "
                "of its colour around a background-coloured middle. Use a solid object, or say "
                "the inside is the same colour and opaque from above",
            )
        if not any(w in dl for w in CONSTRUCTION_WORDS):
            bad(
                "ERROR",
                "element-construction",
                f"element {e.get('abstract', '?')!r} names no construction feature",
            )
        if not any(w in dl for w in USE_MARK_WORDS):
            bad(
                "WARN", "element-use-marks", f"element {e.get('abstract', '?')!r} names no use mark"
            )
        # the whole-prompt budget is checked below; this says WHICH clause to trim
        if len(d.split()) > DETAIL_WORDS_MAX:
            bad(
                "WARN",
                "element-detail-words",
                f"element {e.get('abstract', '?')!r} detail is {len(d.split())} words; aim for "
                f"{DETAIL_WORDS_MAX} or fewer, since the whole prompt caps at "
                f"{TARGET_IMAGE_WORDS[1]}",
            )

    named = [m for m in MATERIALS if re.search(rf"\b{m}\b", t)]
    if named and not any(f in t for f in FINISHES):
        bad(
            "WARN",
            "material-finish",
            f"names {', '.join(named[:3])} with no finish (satin, glazed, brushed, ...): a bare "
            "material word is what made 106 of 201 prior scenes 'wooden'",
        )

    sp = staging_of(v)
    # price only the words the AUTHOR wrote: the lock and edge clauses are the template's, are
    # identical in all 300 stagings, and are there because a measured failure put them there
    structural = len(GT.LOCK_CLAUSE.split()) + len(GT.EDGE_CLAUSE.split())
    nimg = len(GT.prompt_first(sp, "rich").split()) - structural
    if not TARGET_IMAGE_WORDS[0] <= nimg <= TARGET_IMAGE_WORDS[1]:
        level = "ERROR" if nimg > TARGET_IMAGE_WORDS[1] else "WARN"
        bad(
            level,
            "image-prompt-words",
            f"{nimg} authored words (plus {structural} structural); want "
            f"{TARGET_IMAGE_WORDS[0]}-{TARGET_IMAGE_WORDS[1]}",
        )
    nvid = len(GT.prompt_video(sp, "rich").split())
    if nvid > TARGET_VIDEO_WORDS[1]:
        bad(
            "ERROR",
            "video-prompt-words",
            f"{nvid} words; Google's Omni guidance caps useful detail near {TARGET_VIDEO_WORDS[1]}",
        )
    vt = (str(v.get("motion", "")) + " " + str(v.get("motion_detail") or "")).lower()
    if re.search(r"\d+\s*(px|pixel)", vt):
        bad(
            "ERROR",
            "video-pixels",
            "pixel measurements in the video prompt are rendered as on-screen text",
        )
    return out


def check_corpus(variants: list[tuple[str, dict[str, Any]]]) -> list[dict[str, str]]:
    """Corpus-wide rules: the caps and quotas that a per-staging check cannot see."""
    out: list[dict[str, str]] = []

    def bad(level: str, rule: str, msg: str) -> None:
        out.append({"family": "-", "key": "-", "level": level, "rule": rule, "message": msg})

    n = len(variants)
    # No falling back to `key` when `domain_tag` is absent: a staging with no domain would then
    # be compared under its key, which is unique by construction, and so would sit out the one
    # rule this function exists to enforce.  A missing tag is itself the error.
    for fam, v in variants:
        if not v.get("domain_tag"):
            out.append(
                {
                    "family": fam,
                    "key": str(v.get("key", "?")),
                    "level": "ERROR",
                    "rule": "domain-tag-missing",
                    "message": "no domain_tag, so this staging is exempt from the 300-way "
                    "distinctness check it most needs to be inside",
                }
            )
    tags = Counter(v["domain_tag"] for _f, v in variants if v.get("domain_tag"))
    for tag, c in tags.items():
        if c > 1:
            bad("ERROR", "domain-tag-unique", f"domain_tag {tag!r} used {c} times")

    surfaces = Counter(s for _f, v in variants if (s := surface_noun(v)))
    for noun, c in surfaces.most_common():
        if c > 2:
            bad(
                "ERROR",
                "surface-cap",
                f"{c} stagings sit on a {noun} (cap 2; prior campaign: table 39%, desk 23%)",
            )

    joined = [(f, text_of(v)) for f, v in variants]
    for term in CAP_ONE:
        hits = [f for f, t in joined if term in t]
        if len(hits) > 1:
            bad(
                "ERROR",
                "generic-container-cap",
                f"{term!r} in {len(hits)} stagings (cap 1): {', '.join(hits[:6])}",
            )

    mats = Counter()
    for _f, t in joined:
        for m in MATERIALS:
            if re.search(rf"\b{m}\b", t):
                mats[m] += 1
    for m, c in mats.most_common():
        if c > MATERIAL_CAP:
            bad(
                "ERROR",
                "material-cap",
                f"{m!r} in {c} stagings (cap {MATERIAL_CAP}; prior: 'wooden' 106/201)",
            )

    arch: dict[str, list[str]] = defaultdict(list)
    for f, v in variants:
        for a in archetypes_of(v):
            arch[a].append(f)
    scale = n / 300  # the quotas are stated per 300 stagings
    for name, (_words, floor) in ARCHETYPES.items():
        want = max(1, round(floor * scale))
        got = len(arch.get(name, []))
        if got < want:
            bad(
                "ERROR",
                "archetype-quota",
                f"{name}: {got} stagings, floor {want} (prior campaign scored ~0 here)",
            )

    unmatched = [f for f, v in variants if not archetypes_of(v)]
    if len(unmatched) > n * 0.35:
        bad(
            "WARN",
            "archetype-unmatched",
            f"{len(unmatched)}/{n} stagings match no quota archetype; they may all be "
            "the same indoor bench",
        )
    return out


def load(path: Path, ideation: bool) -> list[tuple[str, dict[str, Any]]]:
    """Every staging as ``(family, spec)``, from a registry or an ideation directory."""
    rows: list[tuple[str, dict[str, Any]]] = []
    if ideation:
        for f in sorted(path.glob("*.json")):
            d = json.loads(f.read_text())
            for v in d.get("variants", []):
                rows.append((d.get("family", f.stem), v))
        return rows
    for fam, d in json.loads(path.read_text()).items():
        for v in d.get("variants") or ([d["chosen"]] if d.get("chosen") else []):
            rows.append((fam, v))
    return rows


def check_allocation(
    variants: list[tuple[str, dict[str, Any]]], allocation: dict[str, Any]
) -> list[dict[str, str]]:
    """Every staging must use a domain its family was actually allocated.

    MEASURED 2026-09-17, at 20 of 100 families planned: 11 families had written a
    ``domain_tag`` that was in nobody's pool and not in the reserve, and three of them
    independently invented the SAME name (``tilesetter_screed_floor``).  The instruction to
    copy the allocated tag was in the brief and was simply not followed.

    This matters more than tidiness.  The allocation is what makes the 300 stagings pairwise
    distinct, what holds the archetype floors (162 outdoor against a prior campaign's zero),
    and what keeps two families off the same object class.  A staging that invented its own
    domain has none of those guarantees -- so the claim rests on a plan nobody followed.

    Args:
        variants: ``(family, staging)`` pairs.
        allocation: The parsed ``allocation.json``.

    Returns:
        One ERROR per staging whose domain is neither in its family's pool nor in the reserve.
    """
    pools = {
        fam: {p["domain_tag"] for p in row.get("pool", [])}
        for fam, row in (allocation.get("allocation") or {}).items()
    }
    reserve = set(allocation.get("leftover") or [])
    fit = reserve_fit_checker()
    out: list[dict[str, str]] = []
    for fam, v in variants:
        tag = v.get("domain_tag")
        if not tag:
            continue  # already reported by check_corpus as domain-tag-missing
        mine = pools.get(fam)
        if mine is None:
            continue  # a family the allocation does not cover; not this rule's business
        if tag in mine:
            continue
        if tag in reserve:
            # The reserve is the escape hatch for a setting that cannot stage this family --
            # but it is UNVETTED. Compatibility was only ever solved inside the pool, and
            # measured on the first 20 families, 5 of 21 reserve picks were settings the
            # allocator would never have offered (a geometry-drawing family taking a
            # merge-combine deck, a sorting family taking a device-state tray). Mechanic fit
            # is checkable, so check it rather than trusting the draw.
            why = fit(fam, tag)
            if why:
                out.append(
                    {
                        "family": fam,
                        "key": str(v.get("key", "?")),
                        "level": "ERROR",
                        "rule": "reserve-domain-unfit",
                        "message": f"reserve domain {tag!r} does not fit {fam}: {why}. The "
                        "reserve is unvetted -- only the pool was solved for compatibility",
                    }
                )
            continue
        out.append(
            {
                "family": fam,
                "key": str(v.get("key", "?")),
                "level": "ERROR",
                "rule": "domain-not-allocated",
                "message": f"domain_tag {tag!r} is not in {fam}'s allocated pool "
                f"({', '.join(sorted(mine)) or 'EMPTY'}) and not in the reserve. Use an "
                "allocated domain verbatim, or take one from allocation.json's 'leftover'",
            }
        )
    return out


def reserve_fit_checker() -> Any:
    """A ``(family, domain_tag) -> reason or ''`` test of whether a reserve pick is legal.

    Reuses the allocator's own :func:`bench500_allocate.compatible`, so this asks exactly the
    question the allocation asked and not a stricter one.  Returns a checker that always
    passes when the inputs it needs are missing -- this rule is a guard on top of the pool
    rule, and it must not become a second way for a missing file to block a run.
    """
    try:
        import bench500_allocate as A  # noqa: PLC0415

        lib = {s["domain_tag"]: s for s in A.settings_of(json.loads(A.DEFAULT_LIBRARY.read_text()))}
        fams = {
            k: v
            for k, v in json.loads(A.DEFAULT_MECHANICS.read_text()).items()
            if A.FAMILY_ID.fullmatch(k) and isinstance(v, dict)
        }
        packets = json.loads(A.DEFAULT_PACKETS.read_text())
        cmap_path = REPO / "docs" / "real-omni-v3" / "class-map.json"
        cmap = {
            k.lower(): {x.lower() for x in v}
            for k, v in json.loads(cmap_path.read_text()).items()
            if not k.startswith("_")
        }
    except Exception as exc:  # noqa: BLE001 - any missing input disables the guard, loudly
        logger.warning("reserve-fit guard OFF (%s): reserve picks are unchecked", type(exc).__name__)
        return lambda _fam, _tag: ""

    def check(fam: str, tag: str) -> str:
        s, f, pkt = lib.get(tag), fams.get(fam), packets.get(fam, {})
        if not (s and f):
            return ""
        if A.compatible(f, pkt, s, cmap):
            return ""
        return (
            f"its mechanic classes {sorted(s.get('mechanic_classes', []))} do not carry "
            f"{f.get('mechanic_class')!r}, or it cannot carry the family's hues"
        )

    return check


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--registry", type=Path, default=None)
    p.add_argument("--ideation", type=Path, default=None, help="directory of per-family files")
    p.add_argument(
        "--allocation",
        type=Path,
        default=REPO / "docs" / "real-omni-v3" / "allocation.json",
        help="the central allocation; each staging must use a domain its family was given",
    )
    p.add_argument("--json", type=Path, default=None)
    p.add_argument("--quiet", action="store_true", help="print only the tally")
    a = p.parse_args(argv)
    if not (a.registry or a.ideation):
        p.error("pass --registry or --ideation")
    rows = load(a.ideation or a.registry, bool(a.ideation))
    findings = [f for fam, v in rows for f in check_one(fam, v)] + check_corpus(rows)
    if a.allocation and a.allocation.exists():
        findings += check_allocation(rows, json.loads(a.allocation.read_text()))
    else:
        logger.warning("no allocation at %s: the domain-not-allocated rule is OFF", a.allocation)
    errors = [f for f in findings if f["level"] == "ERROR"]
    warns = [f for f in findings if f["level"] == "WARN"]
    if not a.quiet:
        for f in sorted(findings, key=lambda f: (f["level"], f["rule"], f["family"])):
            print(
                f"{f['level']:5s} {f['rule']:24s} {f['family']:6s} "
                f"{f['key'][:26]:26s} {f['message']}"
            )
    by_rule = Counter(f["rule"] for f in findings)
    print(f"\n{len(rows)} stagings: {len(errors)} errors, {len(warns)} warnings")
    for rule, c in by_rule.most_common():
        print(f"  {c:4d}  {rule}")
    if a.json:
        a.json.write_text(json.dumps({"findings": findings, "n_stagings": len(rows)}, indent=1))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
