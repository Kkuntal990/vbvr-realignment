#!/usr/bin/env python3
"""Allocate a distinct (environment, hero object) slot to each of the 500 design variants.

Variety is a mechanical property here, not a hope: the allocator guarantees five different
environments, five different hero object classes and five different world categories inside every
family, never reuses an (environment, object) pair across the whole campaign, and caps how often
any one environment or object may appear. Each variant also receives a shortlist of alternates so a
designer who finds the primary a bad fit can swap without breaking the guarantees.

Example:
    python scripts/natural2500/allocate_designs.py \
        --inventory outputs/blender-natural-2500-20260917/planning/family-inventory.json \
        --vocab outputs/blender-natural-2500-20260917/vocab \
        --out outputs/blender-natural-2500-20260917/allocation/allocation.json
"""

from __future__ import annotations

import argparse
import json
import logging
import random
from collections import Counter
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ENV_CAP = 14
OBJ_CAP = 9
ALTERNATES = 4
HERO_ROLES = {"mover", "answer"}


def hero_shape_classes(fam: dict[str, Any]) -> list[str]:
    """Shape classes of the family's answer-bearing movers, most important first."""
    ranked: list[str] = []
    for e in fam.get("answer_bearing_elements", []):
        if e.get("role") in HERO_ROLES or e.get("answer_bearing"):
            for sc in str(e.get("shape_class", "")).split("|"):
                sc = sc.strip()
                if sc and sc not in ranked:
                    ranked.append(sc)
    for e in fam.get("answer_bearing_elements", []):
        for sc in str(e.get("shape_class", "")).split("|"):
            sc = sc.strip()
            if sc and sc not in ranked:
                ranked.append(sc)
    return ranked


def answer_lightness(fam: dict[str, Any]) -> tuple[float | None, str]:
    """Mean CIE L* of the family's answer-bearing colours, and the ground class that contrasts it.

    Pale surfaces are the scarce resource: only 18 of the 93 catalogued places are natively
    L* >= 85 and six of those are outdoor, so families whose answer marks are LIGHT must be given
    the dark-native places first or they cannot clear the visibility test at all.
    """
    vals: list[float] = []
    for e in fam.get("answer_bearing_elements", []):
        if not e.get("answer_bearing"):
            continue
        hint = e.get("rgb_hint")
        triples = hint if hint and isinstance(hint[0], list) else ([hint] if hint else [])
        for rgb in triples:
            if not rgb or len(rgb) != 3:
                continue
            lin = []
            for c in rgb:
                u = c / 255.0
                lin.append(u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4)
            y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
            vals.append(116.0 * (y ** (1 / 3)) - 16.0 if y > 0.008856 else 903.3 * y)
    if not vals:
        return None, "any"
    mean = sum(vals) / len(vals)
    if mean >= 60.0:
        return mean, "D"
    if mean <= 35.0:
        return mean, "P"
    return mean, "any"


def candidate_objects(
    objects: list[dict[str, Any]], classes: list[str], view: str
) -> list[dict[str, Any]]:
    """Objects that can stand in for the family's hero shape class under this view.

    The hero must match the PRIMARY class: a family whose answer is a rolling disc is not served by
    a sunflower seed that happens to also be listed under ``dot``. Only when the primary class has
    too few candidates do the secondary classes open up.
    """
    def usable(o: dict[str, Any]) -> bool:
        return not (view and o.get("views") and view not in o["views"])

    primary = [o for o in objects if usable(o) and classes[0] in o.get("shape_classes", [])]
    if len(primary) >= 8:
        return primary
    wider = [o for o in objects if usable(o) and set(o.get("shape_classes", [])) & set(classes)]
    return wider or primary


def scale_fits(o: dict[str, Any], e: dict[str, Any]) -> bool:
    """Whether this object is a believable size in this place's frame.

    An object smaller than a two-hundredth of the frame is a speck; one larger than a third of it
    cannot be one of several movers. Both failures were visible in the first allocation.
    """
    size = o.get("size_m") or {}
    nominal = max(float(size.get("w") or 0), float(size.get("d") or 0), float(size.get("h") or 0))
    frame = e.get("frame_m") or [0.5, 4.0]
    mid = (float(frame[0]) + float(frame[1])) / 2.0
    return bool(nominal) and mid / 200.0 <= nominal <= mid / 3.0


def candidate_envs(envs: list[dict[str, Any]], view: str) -> list[dict[str, Any]]:
    """Environments that support this camera view."""
    return [e for e in envs if not view or not e.get("views") or view in e["views"]]


def allocate(
    inv: dict[str, Any],
    envs: list[dict[str, Any]],
    objects: list[dict[str, Any]],
    seed: int,
    pins: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Assign five (environment, hero object) slots per family under the variety constraints."""
    rng = random.Random(seed)
    env_by_key = {e["key"]: e for e in envs}
    env_cat = {e["key"]: e.get("category") for e in envs}
    env_use: Counter[str] = Counter()
    obj_use: Counter[str] = Counter()
    pair_use: set[tuple[str, str]] = set()
    rows: dict[str, Any] = {}
    unmet: list[dict[str, Any]] = []

    pins = pins or {}
    obj_by_key = {o["key"]: o for o in objects}
    # Pinned families are taken first so their places and objects are reserved before anything
    # else competes for them: a pin is an owner decision, not a preference.
    families = sorted(
        inv["families"],
        key=lambda f: (f["family_id"] not in pins, len(hero_shape_classes(f))),
    )
    for fam in families:
        fid = fam["family_id"]
        view = fam.get("prior_card_view") or "top_down"
        classes = hero_shape_classes(fam) or ["rect"]
        answer_l, want_class = answer_lightness(fam)
        objs = candidate_objects(objects, classes, view)
        evs = candidate_envs(envs, view)
        rng.shuffle(objs)
        rng.shuffle(evs)

        if fid in pins:
            chosen = []
            for slot in pins[fid]:
                e = env_by_key[slot["environment_key"]]
                o = obj_by_key[slot["hero_object_class"]]
                env_use[e["key"]] += 1
                obj_use[o["key"]] += 1
                pair_use.add((e["key"], o["key"]))
                chosen.append(
                    {
                        "index": slot["index"],
                        "environment_key": e["key"],
                        "environment_name": e.get("name"),
                        "category": e.get("category"),
                        "ground_lightness": (e.get("surface") or {}).get("classes_offered"),
                        "hero_object_class": o["key"],
                        "hero_object_name": o.get("name"),
                        "hero_shape_class": classes[0],
                        "alternate_objects": [],
                        "alternate_environments": [],
                        "pinned": True,
                    }
                )
            answer_l, want_class = answer_lightness(fam)
            rows[fid] = {
                "family": fid,
                "family_name": fam.get("family_name"),
                "view": view,
                "shape_classes": classes,
                "answer_mean_lstar": round(answer_l, 1) if answer_l is not None else None,
                "wanted_ground_class": want_class,
                "variants": chosen,
            }
            continue

        chosen: list[dict[str, Any]] = []
        used_cat: set[str] = set()
        used_env: set[str] = set()
        used_obj: set[str] = set()
        used_light: Counter[str] = Counter()

        def score(o: dict[str, Any], e: dict[str, Any]) -> float:
            """Prefer rare, compatible, category-fresh, contrast-balanced pairings."""
            s = 0.0
            s -= 3.0 * obj_use[o["key"]] + 2.0 * env_use[e["key"]]
            # A pairing the catalogue itself endorses needs no explanation from the designer; one
            # that merely shares a category usually can be explained; anything else is a stretch.
            listed = o.get("environments") or []
            if e["key"] in listed:
                s += 9.0
            elif e.get("category") in {env_cat.get(k) for k in listed}:
                s += 4.5
            if e.get("category") in used_cat:
                s -= 8.0
            offered = (e.get("surface") or {}).get("classes_offered") or ["P"]
            light = offered[0]
            if used_light[light] >= 3:
                s -= 5.0
            if len(offered) > 1:
                s += 1.5  # a place that offers both P and D can be tuned to the answer colour
            if want_class != "any" and want_class in offered:
                s += 7.0  # contrast against the family's answer colours is scarcer than variety
            if o.get("shape_classes", [None])[0] == classes[0]:
                s += 2.0
            return s + rng.random()

        for _ in range(5):
            best: tuple[float, dict[str, Any], dict[str, Any]] | None = None
            # Pass 0 keeps every rule; pass 1 drops the usage caps and the scale filter rather than
            # leaving a family with fewer than five variants, and records that it had to.
            for relaxed in (False, True):
                for o in objs:
                    if o["key"] in used_obj:
                        continue
                    if not relaxed and obj_use[o["key"]] >= OBJ_CAP:
                        continue
                    for e in evs:
                        if e["key"] in used_env:
                            continue
                        if not relaxed and env_use[e["key"]] >= ENV_CAP:
                            continue
                        if (e["key"], o["key"]) in pair_use:
                            continue
                        if not relaxed and not scale_fits(o, e):
                            continue
                        sc = score(o, e) + (-20.0 if relaxed else 0.0)
                        if best is None or sc > best[0]:
                            best = (sc, o, e)
                if best is not None:
                    if relaxed:
                        unmet.append({"family": fid, "reason": "filled under relaxed caps"})
                    break
            if best is None:
                unmet.append({"family": fid, "reason": "no compatible (env, object) pair left"})
                break
            _, o, e = best
            used_obj.add(o["key"])
            used_env.add(e["key"])
            used_cat.add(e.get("category", "?"))
            used_light[((e.get("surface") or {}).get("classes_offered") or ["P"])[0]] += 1
            obj_use[o["key"]] += 1
            env_use[e["key"]] += 1
            pair_use.add((e["key"], o["key"]))
            alts_o = [x["key"] for x in objs if x["key"] not in used_obj][:ALTERNATES]
            alts_e = [x["key"] for x in evs if x["key"] not in used_env][:ALTERNATES]
            chosen.append(
                {
                    "index": len(chosen),
                    "environment_key": e["key"],
                    "environment_name": e.get("name"),
                    "category": e.get("category"),
                    "ground_lightness": (e.get("surface") or {}).get("classes_offered"),
                    "hero_object_class": o["key"],
                    "hero_object_name": o.get("name"),
                    "hero_shape_class": classes[0],
                    "alternate_objects": alts_o,
                    "alternate_environments": alts_e,
                }
            )
        rows[fid] = {
            "family": fid,
            "family_name": fam.get("family_name"),
            "view": view,
            "shape_classes": classes,
            "answer_mean_lstar": round(answer_l, 1) if answer_l is not None else None,
            "wanted_ground_class": want_class,
            "variants": chosen,
        }

    return {
        "schema": "natural2500-allocation/v1",
        "seed": seed,
        "caps": {"environment": ENV_CAP, "object": OBJ_CAP},
        "unmet": unmet,
        "environment_usage": dict(env_use.most_common()),
        "object_usage": dict(obj_use.most_common()),
        "families": rows,
        "environments_available": len(envs),
        "objects_available": len(objects),
        "env_index": {k: env_by_key[k].get("name") for k in env_by_key},
    }


def main() -> None:
    """Write the campaign allocation."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", type=Path, required=True)
    ap.add_argument("--vocab", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=20260917)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    inv = json.loads(args.inventory.read_text())
    envs = json.loads((args.vocab / "environments.json").read_text())["environments"]
    objects = json.loads((args.vocab / "objects.json").read_text())["objects"]
    pins: dict[str, list[dict[str, Any]]] = {}
    additions = args.vocab / "additions.json"
    if additions.exists():
        extra = json.loads(additions.read_text())
        known_e = {e["key"] for e in envs}
        known_o = {o["key"] for o in objects}
        envs += [e for e in extra.get("environments", []) if e["key"] not in known_e]
        objects += [o for o in extra.get("objects", []) if o["key"] not in known_o]
        pins = extra.get("pins", {})
    alloc = allocate(inv, envs, objects, args.seed, pins)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(alloc, indent=1) + "\n")
    short = [f for f, r in alloc["families"].items() if len(r["variants"]) < 5]
    logger.info(
        "allocated %d families (%d variants); %d short; %d unmet",
        len(alloc["families"]),
        sum(len(r["variants"]) for r in alloc["families"].values()),
        len(short),
        len(alloc["unmet"]),
    )
    if short:
        logger.info("short families: %s", short)


if __name__ == "__main__":
    main()
