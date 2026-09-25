"""Shared IO and validation for natural-2500 design files (schema natural2500-design/v1)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SCHEMA = "natural2500-design/v1"
VIEWS = {"top_down", "oblique_low", "side"}
LIGHTNESS = {"P", "D", "C"}
ROLES = {"answer", "mover", "static", "structure", "annotation", "dressing"}
BINDINGS = {"keep_hue", "keep_exact", "free"}
CATEGORIES = {
    "domestic",
    "food_drink",
    "workshop",
    "retail",
    "sport_games",
    "transport",
    "industrial",
    "institutional",
    "outdoor_nature",
    "water",
    "performance",
    "lab_technical",
}
MIN_CONSTRUCTION_HERO = 4
MIN_CONSTRUCTION_OTHER = 2
HERO_ROLES = {"answer", "mover"}
MIN_PROPS = 2
MIN_SETTING_WORDS = 45


@dataclass
class Issue:
    """One validation failure."""

    family: str
    variant: str
    field_path: str
    message: str
    severity: str = "error"

    def to_dict(self) -> dict[str, str]:
        """Serialise for JSON reports."""
        return {
            "family": self.family,
            "variant": self.variant,
            "field": self.field_path,
            "message": self.message,
            "severity": self.severity,
        }


@dataclass
class DesignReport:
    """Validation outcome over a set of design files."""

    issues: list[Issue] = field(default_factory=list)
    families: int = 0
    variants: int = 0

    @property
    def errors(self) -> list[Issue]:
        """Only the blocking issues."""
        return [i for i in self.issues if i.severity == "error"]

    def to_dict(self) -> dict[str, Any]:
        """Serialise for JSON reports."""
        return {
            "families": self.families,
            "variants": self.variants,
            "error_count": len(self.errors),
            "warning_count": len(self.issues) - len(self.errors),
            "issues": [i.to_dict() for i in self.issues],
        }


def load_design(path: Path) -> dict[str, Any]:
    """Load one design file."""
    return json.loads(path.read_text())


def _need(obj: dict[str, Any], key: str, fam: str, var: str, out: list[Issue], path: str) -> Any:
    """Fetch a required key, recording an issue when absent or empty."""
    val = obj.get(key)
    if val in (None, "", [], {}):
        out.append(Issue(fam, var, f"{path}.{key}", "missing or empty"))
    return val


def validate_variant(
    design: dict[str, Any],
    v: dict[str, Any],
    elements: set[str],
    out: list[Issue],
    answer_elements: set[str] | None = None,
) -> None:
    """Check one variant against the design spec's rejection checklist."""
    fam = design.get("family", "?")
    key = v.get("key", f"index {v.get('index')}")
    for k in ("index", "key", "title", "one_line", "answer_preservation", "plausibility", "distinct_from"):
        _need(v, k, fam, key, out, "variant")

    world = _need(v, "world", fam, key, out, "variant") or {}
    for k in ("place", "category", "environment_key", "setting"):
        _need(world, k, fam, key, out, "world")
    if world.get("category") and world["category"] not in CATEGORIES:
        out.append(Issue(fam, key, "world.category", f"unknown category {world['category']!r}"))
    setting = str(world.get("setting", ""))
    if len(setting.split()) < MIN_SETTING_WORDS:
        out.append(
            Issue(fam, key, "world.setting", f"{len(setting.split())} words, need >= {MIN_SETTING_WORDS}")
        )

    cam = _need(v, "camera", fam, key, out, "variant") or {}
    if cam.get("view") not in VIEWS:
        out.append(Issue(fam, key, "camera.view", f"view {cam.get('view')!r} not in {sorted(VIEWS)}"))
    if design.get("view") and cam.get("view") != design["view"]:
        out.append(
            Issue(fam, key, "camera.view", f"view {cam.get('view')!r} != family view {design['view']!r}")
        )

    _need(v, "lighting", fam, key, out, "variant")
    ground = _need(v, "ground", fam, key, out, "variant") or {}
    if ground.get("lightness_class") not in LIGHTNESS:
        out.append(Issue(fam, key, "ground.lightness_class", "must be P, D or C"))
    _need(v, "backdrop", fam, key, out, "variant")

    props = v.get("props") or []
    if len(props) < MIN_PROPS:
        out.append(Issue(fam, key, "props", f"{len(props)} props, need >= {MIN_PROPS}"))
    for p in props:
        for k in ("name", "where", "why"):
            _need(p, k, fam, key, out, "props[]")

    refs = v.get("references") or []
    if not refs:
        out.append(Issue(fam, key, "references", "no real-world reference cited", "warning"))
    for r in refs:
        for k in ("url", "what", "use"):
            _need(r, k, fam, key, out, "references[]")

    objs = v.get("objects") or []
    if not objs:
        out.append(Issue(fam, key, "objects", "no objects"))
    mapped: set[str] = set()
    for o in objs:
        eid = o.get("element_id", "?")
        mapped.add(eid)
        if o.get("drop"):
            if not o.get("drop_reason"):
                out.append(Issue(fam, key, f"objects[{eid}].drop_reason", "dropped without a reason"))
            continue
        for k in ("real_object", "object_class", "size_m", "materials"):
            _need(o, k, fam, key, out, f"objects[{eid}]")
        cons = o.get("construction") or []
        floor = MIN_CONSTRUCTION_HERO if o.get("answer_role") in HERO_ROLES else MIN_CONSTRUCTION_OTHER
        if len(cons) < floor:
            out.append(
                Issue(fam, key, f"objects[{eid}].construction", f"{len(cons)} bullets, need >= {floor}")
            )
        if o.get("colour_binding") not in BINDINGS:
            out.append(Issue(fam, key, f"objects[{eid}].colour_binding", "must be keep_hue/keep_exact/free"))
        if o.get("answer_role") not in ROLES:
            out.append(Issue(fam, key, f"objects[{eid}].answer_role", f"unknown role {o.get('answer_role')!r}"))
        if (answer_elements or set()) & {eid} and o.get("colour_binding") == "free":
            out.append(
                Issue(fam, key, f"objects[{eid}].colour_binding", "answer-bearing element cannot be 'free'")
            )
        if o.get("answer_role") == "annotation" and not o.get("mark_presentation"):
            out.append(
                Issue(fam, key, f"objects[{eid}].mark_presentation", "annotation needs a real-world carrier")
            )
    missing = elements - mapped
    if missing:
        out.append(Issue(fam, key, "objects", f"unmapped elements: {sorted(missing)}"))


def catalogue_keys(objects_dir: Path, environments_dir: Path) -> tuple[set[str], set[str]]:
    """Every object and environment key the compiler will accept."""
    objs = {json.loads(p.read_text())["key"] for p in objects_dir.glob("*.json")}
    envs = set()
    for p in environments_dir.glob("*.json"):
        doc = json.loads(p.read_text())
        envs.add(doc.get("id") or doc.get("key") or p.stem)
    return objs, envs


def validate_design(
    design: dict[str, Any],
    elements: set[str],
    answer_elements: set[str] | None = None,
    known_objects: set[str] | None = None,
    known_environments: set[str] | None = None,
) -> list[Issue]:
    """Check one family's design file: schema, five variants, and per-variant rules."""
    out: list[Issue] = []
    fam = design.get("family", "?")
    if design.get("schema") != SCHEMA:
        out.append(Issue(fam, "-", "schema", f"expected {SCHEMA}"))
    variants = design.get("variants") or []
    if len(variants) != 5:
        out.append(Issue(fam, "-", "variants", f"{len(variants)} variants, need exactly 5"))
    keys = [v.get("key") for v in variants]
    if len(set(keys)) != len(keys):
        out.append(Issue(fam, "-", "variants[].key", "duplicate variant keys"))
    envs = [(v.get("world") or {}).get("environment_key") for v in variants]
    if len(set(envs)) != len(envs):
        out.append(Issue(fam, "-", "world.environment_key", f"environments repeat inside the family: {envs}"))
    heroes = []
    for v in variants:
        for o in v.get("objects") or []:
            if o.get("answer_role") in {"mover", "answer"}:
                heroes.append(o.get("object_class"))
                break
    if len(set(heroes)) != len(heroes):
        out.append(Issue(fam, "-", "objects.object_class", f"hero object repeats inside the family: {heroes}"))
    for v in variants:
        validate_variant(design, v, elements, out, answer_elements)
        # A design may only name what the closed catalogue contains; an invented key compiles to
        # nothing and is the failure this check exists to stop.
        if known_environments is not None:
            env = (v.get("world") or {}).get("environment_key")
            if env and env not in known_environments:
                out.append(
                    Issue(fam, v.get("key", "?"), "world.environment_key", f"{env!r} is not in the catalogue")
                )
        if known_objects is not None:
            for o in v.get("objects") or []:
                if o.get("drop"):
                    continue
                key = o.get("object_class")
                if key and key not in known_objects:
                    out.append(
                        Issue(
                            fam,
                            v.get("key", "?"),
                            f"objects[{o.get('element_id')}].object_class",
                            f"{key!r} is not in the catalogue",
                        )
                    )
    return out
