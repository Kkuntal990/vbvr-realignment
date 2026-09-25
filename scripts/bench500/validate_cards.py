#!/usr/bin/env python3
"""Schema checks for bench500 family cards (``configs/bench500/families/<F>.json``).

A card is the contract between the ideation workflow and the plan compiler, so every check here
is one the compiler or the engine would otherwise trip over later, several stages removed from
the cause. FAILURES (non-zero exit):

* JSON parses; ``schema == "bench500-card/v1"``; ``family`` matches the file name; the required
  top-level fields exist with the right types; ``view`` is ``top_down`` or ``side``.
* ``elements``: non-empty, unique ``id`` s, ``role`` in the roles vocabulary, ``rgb_hint`` a
  0-255 triple, a list of triples, or null.
* ``domains``: exactly 5, ``index`` values exactly {0..4}; ``key`` unique within the card and
  across every card checked, and prefixed with the family (``O-27`` -> ``o27_``); ``camera`` in
  the camera vocabulary and compatible with ``view``; ``world_category`` present and distinct
  within the card.
* ``element_map``: every ``element`` resolves to an element id; ``archetype`` is in the engine
  vocabulary, or ``custom:<words>`` with ``plugin.needed == true``; ``colour_rule`` is one of
  ``keep_exact`` / ``keep_hue`` / ``free``, and ``free`` is refused on an answer-bearing element
  (``free`` is decorative-only by contract); ``height_rule`` in the height vocabulary.

WARNINGS (exit 0 unless ``--strict``): element ``shape_class`` outside the state vocabulary,
answer-bearing elements not mapped in a domain (they compile to a fallback decal), ``keep_exact``
on a non-answer-bearing element, missing lighting / ground hints.

**Card v2** (``schema == "bench500-card/v2"``, real-v2 SPEC §2.2 / §7) dispatches on the
schema to its own domain checks; the v1 path above is untouched. v2 FAILURES: ``environment``
is an id in ``configs/bench500/environments``; ``surface`` in {D, P, C, auto} and, unless
``auto``, offered by that environment; ``camera`` among the environment's views; every
``element_map`` entry names exactly one of ``object`` / ``kit`` that exists in
``configs/bench500/objects`` (a kit under ``kit``, a non-kit under ``object``), whose
footprint accepts the domain camera, with a kit covering every shape class of a union element;
exactly one ``scale_anchor: true`` per domain when any solid / flat item / kit is bound, on
such a binding (a domain of marks only takes the environment's nominal scale); a ``light``
object only on a surface class it declares; ``structure_map`` is an object whose values are
the environment's ``structure_bindings`` and whose elements are not also in ``element_map``;
``background`` elements are never mapped; no two domains share environment + surface class;
the removed v1 keys ``archetype`` / ``height_rule`` / ``material_hint`` are absent from
``element_map``; ``overrides`` are dotted paths that resolve into the descriptor; an optional
``variant`` names one the environment declares. v2 WARNINGS: fewer than 5 domains (a pilot
card), removed v1 domain keys still present, an object not registered for the environment.

Example:
    .venv/bin/python scripts/bench500/validate_cards.py configs/bench500/families
    .venv/bin/python scripts/bench500/validate_cards.py configs/bench500/families/O-27.json --json
    .venv/bin/python scripts/bench500/validate_cards.py configs/bench500/pilot \
        --objects configs/bench500/objects --environments configs/bench500/environments
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CARD_SCHEMA = "bench500-card/v1"
CARD_SCHEMA_V2 = "bench500-card/v2"
DOMAINS_PER_CARD = 5
# real-v2 (SPEC §2.2): production cards carry >= 5 domains, pilot cards 2.
DOMAINS_PER_PILOT_CARD = 2
SURFACE_CHOICES: frozenset[str] = frozenset({"D", "P", "C", "auto"})
# Kinds that set the metres-per-pixel scale (SPEC D6): a domain binding any of them needs
# exactly one scale anchor; a domain of marks / lights takes the environment's nominal scale.
ANCHOR_KINDS: frozenset[str] = frozenset({"solid", "flat_item", "kit"})
ELEMENT_MAP_REMOVED_KEYS: tuple[str, ...] = ("archetype", "height_rule", "material_hint")
DOMAIN_REMOVED_KEYS: tuple[str, ...] = (
    "world", "world_category", "setting", "ground", "dressing", "affordance",
)  # fmt: skip
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OBJECTS_DIR = REPO_ROOT / "configs" / "bench500" / "objects"
DEFAULT_ENVIRONMENTS_DIR = REPO_ROOT / "configs" / "bench500" / "environments"

ARCHETYPES: frozenset[str] = frozenset(
    {
        "extruded_slab",
        "ball",
        "stone_puck",
        "coin_token",
        "peg",
        "block",
        "tile",
        "prism",
        "ring_hoop",
        "rope_line",
        "rod_rail",
        "wall_strip",
        "groove",
        "decal_paint",
        "decal_print",
        "emissive_light",
        "liquid_fill",
        "glass_block",
        "beam",
        "foliage",
    }
)
ROLES: frozenset[str] = frozenset(
    {
        "mover",
        "static",
        "appearing",
        "vanishing",
        "recolouring",
        "morphing",
        "structure",
        "annotation_info",
        "annotation_answer",
        "background",
        "text_label",
    }
)
SHAPE_CLASSES: frozenset[str] = frozenset(
    {
        "disc",
        "ring",
        "rect",
        "square",
        "triangle",
        "polygon",
        "line",
        "polyline",
        "arrow",
        "grid",
        "text",
        "dot",
        "region",
        "curve",
    }
)
COLOUR_RULES: frozenset[str] = frozenset({"keep_exact", "keep_hue", "free"})
HEIGHT_RULES: frozenset[str] = frozenset({"low", "medium", "tall", "flat"})
VIEWS: frozenset[str] = frozenset({"top_down", "side"})
CAMERAS: frozenset[str] = frozenset({"top_down", "side", "oblique_low"})
CAMERAS_FOR_VIEW: dict[str, frozenset[str]] = {
    "top_down": frozenset({"top_down", "oblique_low"}),
    "side": frozenset({"side", "oblique_low"}),
}
TIERS: frozenset[str] = frozenset({"T1", "T2", "T3"})
CUSTOM_PREFIX = "custom:"
KEY_BODY = re.compile(r"^[a-z0-9][a-z0-9_]*$")


@dataclass
class CardReport:
    """Validation result for one card.

    Attributes:
        path: Card file.
        family: Family id read from the card (or the file stem).
        failures: Contract violations; any one makes the card invalid.
        warnings: Quality issues that still compile.
    """

    path: str
    family: str
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when the card has no failures."""
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {**asdict(self), "ok": self.ok}


@dataclass
class Registries:
    """The object and environment registries a v2 card is checked against.

    Attributes:
        objects: Object key -> descriptor (``configs/bench500/objects``).
        environments: Environment id -> registry (``configs/bench500/environments``).
    """

    objects: dict[str, dict[str, Any]] = field(default_factory=dict)
    environments: dict[str, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def load(
        cls, objects_dir: Path | None = None, environments_dir: Path | None = None
    ) -> Registries:
        """Read both registries (unreadable or missing files are skipped: they then fail as
        unknown keys, which is the honest outcome for a card that names them)."""
        return cls(
            objects=read_registry(objects_dir or DEFAULT_OBJECTS_DIR),
            environments=read_registry(environments_dir or DEFAULT_ENVIRONMENTS_DIR),
        )


_DEFAULT_REGISTRIES: Registries | None = None


def read_registry(directory: Path) -> dict[str, dict[str, Any]]:
    """Every ``*.json`` object under ``directory`` keyed by file stem."""
    registry: dict[str, dict[str, Any]] = {}
    if not directory.is_dir():
        return registry
    for path in sorted(directory.glob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            document = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as error:
            logger.warning("skipping unreadable %s: %s", path, error)
            continue
        if isinstance(document, dict):
            registry[path.stem] = document
    return registry


def default_registries() -> Registries:
    """The repo's registries, loaded once per process."""
    global _DEFAULT_REGISTRIES
    if _DEFAULT_REGISTRIES is None:
        _DEFAULT_REGISTRIES = Registries.load()
    return _DEFAULT_REGISTRIES


def key_prefix(family: str) -> str:
    """Domain-key prefix for a family id (``O-27`` -> ``o27_``)."""
    return re.sub(r"[^a-z0-9]", "", family.lower()) + "_"


def split_shape_classes(value: Any) -> list[str]:
    """Split a card shape_class (``"disc"``, ``"disc|ring"``, ``["disc", "ring"]``) into names."""
    if isinstance(value, list):
        items = [str(v) for v in value]
    elif isinstance(value, str):
        items = re.split(r"[|/,]", value)
    else:
        return []
    return [item.strip().lower() for item in items if item.strip()]


def is_rgb(value: Any) -> bool:
    """True for a 0-255 RGB triple of numbers."""
    return (
        isinstance(value, (list, tuple))
        and len(value) == 3
        and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in value)
        and all(0 <= c <= 255 for c in value)
    )


def valid_rgb_hint(value: Any) -> bool:
    """True for a triple, a non-empty list of triples, or null."""
    if value is None or is_rgb(value):
        return True
    return isinstance(value, list) and bool(value) and all(is_rgb(v) for v in value)


def normalise_category(value: str) -> str:
    """Case- and punctuation-insensitive category name."""
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def validate_card(
    card: Any, path: Path | None = None, registries: Registries | None = None
) -> CardReport:
    """Validate one parsed card, dispatching on its ``schema``.

    Args:
        card: Parsed JSON document.
        path: File it came from; its stem must equal the card's family.
        registries: Object / environment registries for a v2 card (the repo's own when
            omitted); ignored by the v1 path.

    Returns:
        The report (cross-card key uniqueness is checked by validate_paths).
    """
    if isinstance(card, dict) and card.get("schema") == CARD_SCHEMA_V2:
        return validate_card_v2(card, path, registries)
    return _validate_card_v1(card, path)


def _check_header(
    card: dict[str, Any], path: Path | None, report: CardReport, schema: str
) -> tuple[str, bool, dict[str, dict[str, Any]]]:
    """The top-level and ``elements`` checks shared by v1 and v2 (v1's, moved verbatim).

    Returns:
        ``(family, plugin_needed, element_ids)``.
    """
    stem = path.stem if path is not None else ""
    fail = report.failures.append
    warn = report.warnings.append
    if card.get("schema") != schema:
        fail(f"schema is {card.get('schema')!r}, want {schema!r}")
    family = card.get("family")
    if not isinstance(family, str) or not re.fullmatch(r"[GO]-\d+", family):
        fail(f"family {family!r} is not a family id like 'O-27'")
        family = stem or ""
    elif path is not None and stem != family:
        fail(f"family {family!r} does not match file name {path.name!r}")
    report.family = family
    for name in ("split", "generator", "task"):
        if not isinstance(card.get(name), str) or not card.get(name):
            fail(f"{name} missing or not a string")
    if card.get("view") not in VIEWS:
        fail(f"view {card.get('view')!r} not in {sorted(VIEWS)}")
    if "tier" in card and card.get("tier") not in TIERS:
        warn(f"tier {card.get('tier')!r} not in {sorted(TIERS)}")

    plugin = card.get("plugin")
    plugin_needed = isinstance(plugin, dict) and plugin.get("needed") is True
    if not isinstance(plugin, dict) or not isinstance(plugin.get("needed"), bool):
        fail("plugin must be an object with a boolean 'needed'")

    elements = card.get("elements")
    element_ids: dict[str, dict[str, Any]] = {}
    if not isinstance(elements, list) or not elements:
        fail("elements must be a non-empty list")
        elements = []
    for position, element in enumerate(elements):
        if not isinstance(element, dict):
            fail(f"elements[{position}] is not an object")
            continue
        element_id = element.get("id")
        if not isinstance(element_id, str) or not element_id:
            fail(f"elements[{position}] has no id")
            continue
        if element_id in element_ids:
            fail(f"element id {element_id!r} is duplicated")
        element_ids[element_id] = element
        if element.get("role") not in ROLES:
            fail(f"element {element_id!r} role {element.get('role')!r} not in the roles vocab")
        if not valid_rgb_hint(element.get("rgb_hint")):
            fail(f"element {element_id!r} rgb_hint {element.get('rgb_hint')!r} is not RGB")
        shapes = split_shape_classes(element.get("shape_class"))
        unknown = [s for s in shapes if s not in SHAPE_CLASSES]
        if not shapes:
            warn(f"element {element_id!r} has no shape_class")
        elif unknown:
            warn(f"element {element_id!r} shape_class {unknown} outside the state vocabulary")
        if not isinstance(element.get("answer_bearing"), bool):
            fail(f"element {element_id!r} answer_bearing must be a boolean")
    return family, plugin_needed, element_ids


def _validate_card_v1(card: Any, path: Path | None = None) -> CardReport:
    """Validate one parsed v1 card (the original checks, unchanged)."""
    stem = path.stem if path is not None else ""
    report = CardReport(path=str(path) if path else "", family=stem)
    fail = report.failures.append
    warn = report.warnings.append
    if not isinstance(card, dict):
        fail("card is not a JSON object")
        return report
    family, plugin_needed, element_ids = _check_header(card, path, report, CARD_SCHEMA)

    domains = card.get("domains")
    if not isinstance(domains, list):
        fail("domains must be a list")
        return report
    # A card carries at least DOMAINS_PER_CARD domains.  The 2026-09-15 re-seed appends
    # corrective domains 5..7 to the 44 families whose first five all failed, so the rule is
    # "at least five, contiguous from zero", not "exactly five".
    count = len(domains)
    if count < DOMAINS_PER_CARD:
        fail(f"{count} domains, want at least {DOMAINS_PER_CARD}")
    indexes = [d.get("index") for d in domains if isinstance(d, dict)]
    if sorted(i for i in indexes if isinstance(i, int)) != list(range(count)) or any(
        not isinstance(i, int) or isinstance(i, bool) for i in indexes
    ):
        fail(f"domain indexes {indexes}, want each of 0..{count - 1} exactly once")

    prefix = key_prefix(family) if family else ""
    seen_keys: set[str] = set()
    seen_categories: dict[str, int] = {}
    view = card.get("view")
    for position, domain in enumerate(domains):
        if not isinstance(domain, dict):
            fail(f"domains[{position}] is not an object")
            continue
        label = f"domain {domain.get('index', position)}"
        key = domain.get("key")
        if not isinstance(key, str) or not key:
            fail(f"{label} has no key")
        else:
            label = f"domain {domain.get('index', position)} ({key})"
            if key in seen_keys:
                fail(f"{label} key is duplicated within the card")
            seen_keys.add(key)
            if prefix and not key.startswith(prefix):
                fail(f"{label} key is not prefixed with {prefix!r}")
            elif prefix and not KEY_BODY.fullmatch(key[len(prefix) :] or "-"):
                fail(f"{label} key body must be lowercase [a-z0-9_] after {prefix!r}")
        category = domain.get("world_category")
        if not isinstance(category, str) or not category.strip():
            fail(f"{label} world_category missing")
        else:
            norm = normalise_category(category)
            if norm in seen_categories:
                fail(
                    f"{label} world_category {category!r} repeats domain "
                    f"{seen_categories[norm]}; categories must be distinct within a card"
                )
            seen_categories.setdefault(norm, domain.get("index", position))
        camera = domain.get("camera")
        if camera not in CAMERAS:
            fail(f"{label} camera {camera!r} not in {sorted(CAMERAS)}")
        elif view in CAMERAS_FOR_VIEW and camera not in CAMERAS_FOR_VIEW[view]:
            fail(f"{label} camera {camera!r} is incompatible with view {view!r}")
        lighting = domain.get("lighting")
        if not isinstance(lighting, dict):
            warn(f"{label} has no lighting object")
        elif not lighting.get("hdri_hint") and not lighting.get("mood"):
            warn(f"{label} lighting has neither hdri_hint nor mood")
        ground = domain.get("ground")
        if not isinstance(ground, dict):
            fail(f"{label} ground must be an object")
        elif not ground.get("material_hint") and not ground.get("description"):
            warn(f"{label} ground has neither material_hint nor description")
        element_map = domain.get("element_map")
        if not isinstance(element_map, list):
            fail(f"{label} element_map must be a list")
            continue
        mapped: set[str] = set()
        for entry_pos, entry in enumerate(element_map):
            if not isinstance(entry, dict):
                fail(f"{label} element_map[{entry_pos}] is not an object")
                continue
            element_id = entry.get("element")
            where = f"{label} element_map[{entry_pos}] ({element_id})"
            if element_id not in element_ids:
                fail(f"{where} element does not resolve to an element id")
                element = {}
            else:
                element = element_ids[element_id]
                if element_id in mapped:
                    fail(f"{where} element is mapped twice in one domain")
                mapped.add(element_id)
            archetype = entry.get("archetype")
            if not isinstance(archetype, str) or not archetype:
                fail(f"{where} archetype missing")
            elif archetype.startswith(CUSTOM_PREFIX):
                if not archetype[len(CUSTOM_PREFIX) :].strip():
                    fail(f"{where} custom archetype has no words")
                if not plugin_needed:
                    fail(f"{where} archetype {archetype!r} requires plugin.needed = true")
            elif archetype not in ARCHETYPES:
                fail(f"{where} archetype {archetype!r} not in the engine vocabulary")
            rule = entry.get("colour_rule")
            if rule not in COLOUR_RULES:
                fail(f"{where} colour_rule {rule!r} not in {sorted(COLOUR_RULES)}")
            elif rule == "free" and element.get("answer_bearing") is True:
                fail(f"{where} colour_rule 'free' on an answer-bearing element")
            elif rule == "keep_exact" and element.get("answer_bearing") is False:
                warn(f"{where} keep_exact on a non-answer-bearing element disables AgX for it")
            height = entry.get("height_rule")
            if height is not None and height not in HEIGHT_RULES:
                fail(f"{where} height_rule {height!r} not in {sorted(HEIGHT_RULES)}")
        for element_id, element in element_ids.items():
            if element.get("answer_bearing") is True and element_id not in mapped:
                warn(f"{label} does not map answer-bearing element {element_id!r}")
    return report


def resolve_override(descriptor: dict[str, Any], dotted: str) -> tuple[bool, Any]:
    """Resolve a dotted override path (``size_m.nominal``) inside a descriptor.

    Returns:
        ``(found, current_value)``.
    """
    node: Any = descriptor
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False, None
        node = node[part]
    return True, node


def _check_element_map_v2(
    domain: dict[str, Any],
    label: str,
    element_ids: dict[str, dict[str, Any]],
    environment: dict[str, Any] | None,
    camera: Any,
    surface: Any,
    registries: Registries,
    report: CardReport,
) -> set[str]:
    """Validate one v2 ``element_map``; return the elements it maps."""
    fail, warn = report.failures.append, report.warnings.append
    env_id = domain.get("environment")
    element_map = domain.get("element_map")
    mapped: set[str] = set()
    if not isinstance(element_map, list):
        fail(f"{label} element_map must be a list")
        return mapped
    anchors: list[str] = []
    anchor_needed = False
    for entry_pos, entry in enumerate(element_map):
        if not isinstance(entry, dict):
            fail(f"{label} element_map[{entry_pos}] is not an object")
            continue
        element_id = entry.get("element")
        where = f"{label} element_map[{entry_pos}] ({element_id})"
        element: dict[str, Any] = {}
        if element_id not in element_ids:
            fail(f"{where} element does not resolve to an element id")
        else:
            element = element_ids[element_id]
            if element_id in mapped:
                fail(f"{where} element is mapped twice in one domain")
            mapped.add(element_id)
            if element.get("role") == "background":
                fail(f"{where} maps a background element (the surface is the background)")
        removed = [k for k in ELEMENT_MAP_REMOVED_KEYS if k in entry]
        if removed:
            fail(f"{where} carries v1 keys {removed}; the object descriptor owns them in v2")
        has_object, has_kit = "object" in entry, "kit" in entry
        if has_object == has_kit:
            fail(f"{where} must name exactly one of object / kit")
        key = entry.get("kit") if has_kit else entry.get("object")
        descriptor = registries.objects.get(key) if isinstance(key, str) else None
        if descriptor is None:
            fail(f"{where} {'kit' if has_kit else 'object'} {key!r} is not in the object registry")
        else:
            kind = descriptor.get("kind")
            if has_kit and kind != "kit":
                fail(f"{where} kit {key!r} is kind {kind!r}, not a kit")
            elif has_object and kind == "kit":
                fail(f"{where} object {key!r} is a kit; bind it under 'kit'")
            footprint = descriptor.get("footprint") or {}
            accepted = split_shape_classes((footprint.get(camera) or {}).get("class"))
            if camera in CAMERAS and not accepted:
                fail(f"{where} {key!r} is unusable from camera {camera!r} (blocked_footprint)")
            elif has_kit:
                members = descriptor.get("members") or {}
                missing = [
                    c for c in split_shape_classes(element.get("shape_class")) if c not in members
                ]
                if missing:
                    fail(f"{where} kit {key!r} has no member for shape classes {missing}")
            if kind in ANCHOR_KINDS:
                anchor_needed = True
            if kind == "light" and isinstance(surface, str) and surface != "auto":
                # A light rides whatever is under it (O-15 B's LED sits in the black puck on a
                # white top), so the compiler's contrast predictor decides (blocked_contrast);
                # the card only hears that the descriptor did not declare this class.
                allowed = descriptor.get("surfaces_ok")
                if isinstance(allowed, list) and surface not in allowed:
                    warn(
                        f"{where} light {key!r} declares surfaces {allowed}, domain is "
                        f"{surface!r}: the contrast predictor must clear it (SPEC §4.3 tier 2)"
                    )
            if isinstance(env_id, str) and env_id not in (descriptor.get("envs") or []):
                warn(f"{where} {key!r} is not registered for environment {env_id!r}")
            if entry.get("scale_anchor") is True and kind not in ANCHOR_KINDS:
                fail(f"{where} scale_anchor on a {kind!r} object (only solids / flat items / kits)")
            overrides = entry.get("overrides", {})
            if not isinstance(overrides, dict):
                fail(f"{where} overrides must be an object of dotted paths")
            else:
                for dotted, value in overrides.items():
                    found, current = resolve_override(descriptor, str(dotted))
                    if not found:
                        fail(f"{where} override {dotted!r} does not resolve into {key!r}")
                    elif (
                        current is not None
                        and type(current) is not type(value)
                        and not (
                            isinstance(current, (int, float)) and isinstance(value, (int, float))
                        )
                    ):
                        warn(f"{where} override {dotted!r} changes the field's type")
        rule = entry.get("colour_rule")
        if rule not in COLOUR_RULES:
            fail(f"{where} colour_rule {rule!r} not in {sorted(COLOUR_RULES)}")
        elif rule == "free" and element.get("answer_bearing") is True:
            fail(f"{where} colour_rule 'free' on an answer-bearing element")
        elif rule == "keep_exact" and element.get("answer_bearing") is False:
            warn(f"{where} keep_exact on a non-answer-bearing element disables AgX for it")
        anchor = entry.get("scale_anchor", False)
        if not isinstance(anchor, bool):
            fail(f"{where} scale_anchor must be a boolean")
        elif anchor:
            anchors.append(str(element_id))
        pose = entry.get("pose_deg")
        if pose is not None and (isinstance(pose, bool) or not isinstance(pose, (int, float))):
            fail(f"{where} pose_deg must be null or a number")
        if "notes" in entry and not isinstance(entry.get("notes"), str):
            fail(f"{where} notes must be a string")
    if anchor_needed and len(anchors) != 1:
        fail(
            f"{label} binds a solid / flat item / kit but has {len(anchors)} scale anchors "
            f"{anchors}; exactly one is required (SPEC D6)"
        )
    for element_id, element in element_ids.items():
        if element.get("answer_bearing") is True and element_id not in mapped:
            warn(f"{label} does not map answer-bearing element {element_id!r}")
    return mapped


def validate_card_v2(
    card: dict[str, Any], path: Path | None = None, registries: Registries | None = None
) -> CardReport:
    """Validate one parsed v2 card against the object and environment registries.

    Args:
        card: Parsed JSON document with ``schema == "bench500-card/v2"``.
        path: File it came from; its stem must equal the card's family.
        registries: Registries to resolve keys against (the repo's own when omitted).

    Returns:
        The report.
    """
    stem = path.stem if path is not None else ""
    report = CardReport(path=str(path) if path else "", family=stem)
    fail, warn = report.failures.append, report.warnings.append
    registries = registries if registries is not None else default_registries()
    family, _plugin_needed, element_ids = _check_header(card, path, report, CARD_SCHEMA_V2)

    domains = card.get("domains")
    if not isinstance(domains, list):
        fail("domains must be a list")
        return report
    count = len(domains)
    if count < DOMAINS_PER_PILOT_CARD:
        fail(f"{count} domains, want at least {DOMAINS_PER_PILOT_CARD}")
    elif count < DOMAINS_PER_CARD:
        warn(f"{count} domains: a pilot card; production cards carry at least {DOMAINS_PER_CARD}")
    indexes = [d.get("index") for d in domains if isinstance(d, dict)]
    if sorted(i for i in indexes if isinstance(i, int)) != list(range(count)) or any(
        not isinstance(i, int) or isinstance(i, bool) for i in indexes
    ):
        fail(f"domain indexes {indexes}, want each of 0..{count - 1} exactly once")

    prefix = key_prefix(family) if family else ""
    seen_keys: set[str] = set()
    seen_stagings: dict[tuple[str, str], Any] = {}
    view = card.get("view")
    for position, domain in enumerate(domains):
        if not isinstance(domain, dict):
            fail(f"domains[{position}] is not an object")
            continue
        label = f"domain {domain.get('index', position)}"
        key = domain.get("key")
        if not isinstance(key, str) or not key:
            fail(f"{label} has no key")
        else:
            label = f"domain {domain.get('index', position)} ({key})"
            if key in seen_keys:
                fail(f"{label} key is duplicated within the card")
            seen_keys.add(key)
            if prefix and not key.startswith(prefix):
                fail(f"{label} key is not prefixed with {prefix!r}")
            elif prefix and not KEY_BODY.fullmatch(key[len(prefix) :] or "-"):
                fail(f"{label} key body must be lowercase [a-z0-9_] after {prefix!r}")
        stale = [k for k in DOMAIN_REMOVED_KEYS if k in domain]
        if stale:
            warn(f"{label} still carries v1 keys {stale}; the environment registry owns them")

        env_id = domain.get("environment")
        environment = registries.environments.get(env_id) if isinstance(env_id, str) else None
        if environment is None:
            fail(f"{label} environment {env_id!r} is not in the environment registry")
        surface = domain.get("surface")
        if surface not in SURFACE_CHOICES:
            fail(f"{label} surface {surface!r} not in {sorted(SURFACE_CHOICES)}")
        elif environment is not None and surface != "auto":
            offered = environment.get("surface") or {}
            if not isinstance(offered, dict) or offered.get(surface) is None:
                fail(f"{label} surface {surface!r} is not offered by {env_id!r}")
        variant = domain.get("variant")
        if variant is not None:
            variants = (environment or {}).get("variants") or {}
            if not isinstance(variant, str) or variant not in variants:
                fail(f"{label} variant {variant!r} is not declared by {env_id!r}")
        camera = domain.get("camera")
        if camera not in CAMERAS:
            fail(f"{label} camera {camera!r} not in {sorted(CAMERAS)}")
        else:
            if view in CAMERAS_FOR_VIEW and camera not in CAMERAS_FOR_VIEW[view]:
                fail(f"{label} camera {camera!r} is incompatible with view {view!r}")
            if environment is not None and camera not in (environment.get("views") or []):
                fail(f"{label} camera {camera!r} is not a view {env_id!r} offers")
        lighting = domain.get("lighting")
        if lighting is not None:
            if not isinstance(lighting, dict) or not set(lighting) <= {"hdri_hint", "time"}:
                fail(f"{label} lighting may only override hdri_hint / time in v2")
        if isinstance(env_id, str) and isinstance(surface, str):
            staging = (env_id, surface)
            if staging in seen_stagings:
                fail(
                    f"{label} repeats environment + surface {staging} of domain "
                    f"{seen_stagings[staging]}; two domains may not share both (distinct_from)"
                )
            seen_stagings.setdefault(staging, domain.get("index", position))

        mapped = _check_element_map_v2(
            domain, label, element_ids, environment, camera, surface, registries, report
        )

        structure_map = domain.get("structure_map")
        if not isinstance(structure_map, dict):
            fail(f"{label} structure_map must be an object (element -> structure binding key)")
        else:
            bindings = (environment or {}).get("structure_bindings") or {}
            allowed = {v for v in bindings.values() if isinstance(v, str)}
            for element_id, binding_key in structure_map.items():
                where = f"{label} structure_map[{element_id!r}]"
                if element_id not in element_ids:
                    fail(f"{where} does not resolve to an element id")
                elif element_id in mapped:
                    fail(f"{where} is also in element_map; a structure has one route")
                elif element_ids[element_id].get("role") not in (
                    "structure",
                    "static",
                    "background",
                ):
                    warn(f"{where} binds a {element_ids[element_id].get('role')!r} element")
                if environment is not None and binding_key not in allowed:
                    fail(
                        f"{where} = {binding_key!r} is not a structure_bindings value of "
                        f"{env_id!r} {sorted(allowed)}"
                    )
        for name in ("description", "answer_preservation", "distinct_from"):
            if name in domain and not isinstance(domain.get(name), str):
                fail(f"{label} {name} must be a string")
    return report


def load_and_validate(path: Path, registries: Registries | None = None) -> tuple[Any, CardReport]:
    """Read one card file and validate it.

    Args:
        path: Card JSON file.
        registries: Registries for a v2 card (the repo's own when omitted).

    Returns:
        ``(card_or_None, report)``.
    """
    try:
        card = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        report = CardReport(path=str(path), family=path.stem)
        report.failures.append(f"unreadable: {error}")
        return None, report
    return card, validate_card(card, path, registries)


def card_paths(targets: list[Path]) -> list[Path]:
    """Expand directories into their ``*.json`` cards, sorted."""
    paths: list[Path] = []
    for target in targets:
        if target.is_dir():
            paths.extend(sorted(p for p in target.glob("*.json") if not p.name.startswith(".")))
        else:
            paths.append(target)
    return paths


def validate_paths(paths: list[Path], registries: Registries | None = None) -> list[CardReport]:
    """Validate cards and check domain-key uniqueness across all of them.

    Args:
        paths: Card files.
        registries: Registries for v2 cards (the repo's own when omitted).

    Returns:
        One report per card.
    """
    reports: list[CardReport] = []
    owners: dict[str, str] = {}
    for path in paths:
        card, report = load_and_validate(path, registries)
        if isinstance(card, dict) and isinstance(card.get("domains"), list):
            for domain in card["domains"]:
                key = domain.get("key") if isinstance(domain, dict) else None
                if not isinstance(key, str) or not key:
                    continue
                owner = owners.get(key)
                if owner is not None and owner != str(path):
                    report.failures.append(f"domain key {key!r} is already used by {owner}")
                owners.setdefault(key, str(path))
        reports.append(report)
    return reports


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("targets", nargs="+", type=Path, help="card files or directories")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="print the reports as JSON")
    parser.add_argument("--report", type=Path, default=None, help="also write reports here")
    parser.add_argument(
        "--objects", type=Path, default=None, help="object registry directory (v2 cards)"
    )
    parser.add_argument(
        "--environments", type=Path, default=None, help="environment registry dir (v2 cards)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Validate cards and return the exit code.

    Args:
        argv: Optional argument list (defaults to sys.argv).

    Returns:
        0 when every card passes, 1 on any failure (or warning under --strict), 2 when no
        card was found.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    paths = card_paths(args.targets)
    if not paths:
        logger.error("no cards found under %s", [str(t) for t in args.targets])
        return 2
    registries = None
    if args.objects is not None or args.environments is not None:
        registries = Registries.load(args.objects, args.environments)
    reports = validate_paths(paths, registries)
    bad = 0
    for report in reports:
        failed = bool(report.failures) or (args.strict and bool(report.warnings))
        bad += failed
        if not args.json:
            status = "FAIL" if failed else "ok"
            print(
                f"{status:4s} {report.family or report.path}  "
                f"{len(report.failures)} failures, {len(report.warnings)} warnings"
            )
            for message in report.failures:
                print(f"     FAIL {message}")
            for message in report.warnings:
                print(f"     warn {message}")
    document = {
        "cards": len(reports),
        "failed": bad,
        "strict": args.strict,
        "reports": [r.to_dict() for r in reports],
    }
    if args.json:
        print(json.dumps(document, indent=2))
    else:
        print(f"{len(reports)} cards, {bad} failed")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(document, indent=2) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
