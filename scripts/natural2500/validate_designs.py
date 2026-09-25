#!/usr/bin/env python3
"""Validate natural-2500 design files against the design spec, one family or all of them.

Checks the per-variant rejection checklist (see ``docs/natural-2500/DESIGN-SPEC.md``) plus the
campaign-wide variety rules: no (environment, object) pair twice, and no environment or object
used more often than its cap.

Example:
    python scripts/natural2500/validate_designs.py --family O-24
    python scripts/natural2500/validate_designs.py --all --report outputs/.../design_report.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import design_io as dio  # noqa: E402

logger = logging.getLogger(__name__)

ROOT = Path("outputs/blender-natural-2500-20260917")
ENV_CAP = 14
OBJ_CAP = 9


def element_sets(inventory: Path) -> dict[str, tuple[set[str], set[str]]]:
    """All element ids and the answer-bearing subset, per family."""
    inv = json.loads(inventory.read_text())
    out = {}
    for fam in inv["families"]:
        els = fam.get("answer_bearing_elements", [])
        out[fam["family_id"]] = (
            {e["id"] for e in els},
            {e["id"] for e in els if e.get("answer_bearing")},
        )
    return out


def cross_family_issues(designs: list[dict]) -> list[dio.Issue]:
    """Campaign-wide variety checks."""
    issues: list[dio.Issue] = []
    pairs: dict[tuple[str, str], str] = {}
    env_use: Counter[str] = Counter()
    obj_use: Counter[str] = Counter()
    for d in designs:
        fam = d.get("family", "?")
        for v in d.get("variants", []):
            env = (v.get("world") or {}).get("environment_key")
            hero = next(
                (o.get("object_class") for o in v.get("objects", []) if o.get("answer_role") in {"mover", "answer"}),
                None,
            )
            if not env or not hero:
                continue
            env_use[env] += 1
            obj_use[hero] += 1
            prev = pairs.get((env, hero))
            if prev:
                issues.append(
                    dio.Issue(fam, v.get("key", "?"), "variety", f"(env, object) pair already used by {prev}")
                )
            else:
                pairs[(env, hero)] = f"{fam}:{v.get('key')}"
    for env, n in env_use.items():
        if n > ENV_CAP:
            issues.append(dio.Issue("-", "-", "variety", f"environment {env} used {n} times (cap {ENV_CAP})", "warning"))
    for obj, n in obj_use.items():
        if n > OBJ_CAP:
            issues.append(dio.Issue("-", "-", "variety", f"object {obj} used {n} times (cap {OBJ_CAP})", "warning"))
    return issues


def main() -> None:
    """Validate one design file or the whole campaign."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    sets = element_sets(args.root / "planning" / "family-inventory.json")
    known_objects, known_environments = dio.catalogue_keys(
        Path("configs/bench500/objects"), Path("configs/bench500/environments")
    )
    # Places still being built are not yet on disk; fold in the campaign vocabulary so a design is
    # not failed for naming a place whose descriptor is queued behind it.
    import json as _json

    vocab = args.root / "vocab"
    for name, field, target in (
        ("environments.json", "environments", known_environments),
        ("objects.json", "objects", known_objects),
        ("additions.json", "environments", known_environments),
        ("additions.json", "objects", known_objects),
    ):
        path = vocab / name
        if path.exists():
            doc = _json.loads(path.read_text())
            target.update(e["key"] for e in doc.get(field, []))
    paths = (
        sorted((args.root / "designs").glob("*.json"))
        if args.all or not args.family
        else [args.root / "designs" / f"{args.family}.json"]
    )
    report = dio.DesignReport()
    designs = []
    for path in paths:
        if not path.exists():
            logger.error("missing design file %s", path)
            raise SystemExit(2)
        design = dio.load_design(path)
        designs.append(design)
        els, answers = sets.get(design.get("family", ""), (set(), set()))
        report.issues.extend(
            dio.validate_design(design, els, answers, known_objects, known_environments)
        )
        report.families += 1
        report.variants += len(design.get("variants", []))
    if args.all or not args.family:
        report.issues.extend(cross_family_issues(designs))

    for issue in report.issues[:60]:
        logger.info("%s %s %s %s — %s", issue.severity.upper(), issue.family, issue.variant, issue.field_path, issue.message)
    logger.info(
        "%d families, %d variants, %d errors, %d warnings",
        report.families,
        report.variants,
        len(report.errors),
        len(report.issues) - len(report.errors),
    )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report.to_dict(), indent=1) + "\n")
    raise SystemExit(1 if report.errors else 0)


if __name__ == "__main__":
    main()
