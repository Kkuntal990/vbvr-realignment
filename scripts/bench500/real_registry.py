#!/usr/bin/env python3
"""Object and environment registries for the real-v2 compile path (SPEC sections 2.1, 3.1).

``configs/bench500/objects/<key>.json`` (schema ``bench500-object/v1``) describes one real
object -- what it is built from, its silhouette per camera, its real size, what its colour can
carry and what it may honestly do over time; ``configs/bench500/environments/<id>.json``
(schema ``bench500-environment/v1``) describes one scene template -- surfaces per class, board,
frame kit, props, lighting, structure bindings. A card v2 binds elements to object keys (or a
kit key) and a domain to an environment id; this module resolves those names to descriptors.

Reads the JSON directly (the registries builder's loaders are not exposed yet). Every descriptor
is returned as a plain dict so the compiler and the tests share one shape; ``overrides``
(``{"size_m.nominal": 0.10}``) are applied as dotted paths into a deep copy.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

from validate_cards import CardReport, key_prefix, split_shape_classes

logger = logging.getLogger(__name__)

CARD_SCHEMA_V2 = "bench500-card/v2"
OBJECT_SCHEMA = "bench500-object/v1"
ENVIRONMENT_SCHEMA = "bench500-environment/v1"
GATE_VERSION = "real-v2.0"
PROC_PREFIX = "proc:"
MODEL_PREFIX = "model:"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OBJECTS_DIR = REPO_ROOT / "configs" / "bench500" / "objects"
DEFAULT_ENVIRONMENTS_DIR = REPO_ROOT / "configs" / "bench500" / "environments"

OBJECT_KINDS: frozenset[str] = frozenset(
    {"solid", "flat_item", "mark", "light", "fluid", "emissive_device", "structure", "kit"}
)
SURFACE_CLASSES: frozenset[str] = frozenset({"D", "P", "C", "auto"})
HEADINGS: frozenset[str] = frozenset({"none", "axial", "front", "turn_in_place"})
CARRIERS: frozenset[str] = frozenset({"none", "rim", "band", "plate"})
CAMERAS: frozenset[str] = frozenset({"top_down", "oblique_low", "side"})
CAMERAS_FOR_VIEW: dict[str, frozenset[str]] = {
    "top_down": frozenset({"top_down", "oblique_low"}),
    "side": frozenset({"side", "oblique_low"}),
}
COLOUR_RULES: frozenset[str] = frozenset({"keep_exact", "keep_hue", "free"})
KEY_BODY = re.compile(r"^[a-z0-9][a-z0-9_]*$")
# Kinds whose objects stand on the surface with a real size (they need the scale anchor).
SIZED_KINDS: frozenset[str] = frozenset({"solid", "flat_item"})

# The 20 v1 archetypes stay valid object keys (SPEC D1): an element_map entry naming one binds
# the primitive itself, with no descriptor file. Kind by what the primitive honestly is.
V1_ARCHETYPE_KINDS: dict[str, str] = {
    "extruded_slab": "solid",
    "ball": "solid",
    "stone_puck": "solid",
    "coin_token": "flat_item",
    "peg": "solid",
    "block": "solid",
    "tile": "flat_item",
    "prism": "solid",
    "ring_hoop": "solid",
    "rope_line": "solid",
    "rod_rail": "structure",
    "wall_strip": "structure",
    "groove": "structure",
    "decal_paint": "mark",
    "decal_print": "mark",
    "emissive_light": "light",
    "liquid_fill": "fluid",
    "glass_block": "solid",
    "beam": "light",
    "foliage": "structure",
}
# Environment structure bindings (PILOT ``objects.structure_bindings``) realised on the v1
# structure primitives at the layer's exact footprint (SPEC 3.1). A registry descriptor with the
# same key overrides this table.
STRUCTURE_BINDING_ARCHETYPES: dict[str, str] = {
    "cushion_rail": "rod_rail",
    "table_rail": "rod_rail",
    "bench_lip": "rod_rail",
    "deck_edge": "rod_rail",
    "kerb": "rod_rail",
    "bay_lines": "decal_paint",
    "baseplate_grid": "groove",
}
# Finish word -> Principled roughness (SPEC 1: solid_material roughness 0.35-0.6; D11 satin 0.35).
FINISH_ROUGHNESS: dict[str, float] = {"matte": 0.6, "satin": 0.35, "gloss": 0.15}
# Kind defaults for the dynamics table (SPEC 4.2 blocked_dynamics); a descriptor's own
# ``dynamics`` block refines them field by field.
DYNAMICS_DEFAULTS: dict[str, dict[str, Any]] = {
    "solid": {
        "translate": True,
        "rotate": "invisible",
        "scale": False,
        "recolour": False,
        "appear": "edge_only",
        "vanish": "edge_or_pocket",
        "overlap": "forbid",
        "stack": False,
    },
    "flat_item": {
        "translate": True,
        "rotate": "axial",
        # stacked flat items merge and split in the state's visible masks (G-3/00000's t0 and
        # t10 are two same-hue pieces fused into one blob while they overlap), so the visible
        # area is not the item's size; a descriptor may still forbid scale
        "scale": True,
        "recolour": False,
        "appear": "any",
        "vanish": "any",
        "overlap": "stack",
        "stack": True,
    },
    "mark": {
        "translate": False,
        "rotate": "none",
        "scale": True,  # drawn progressively
        "recolour": False,
        "appear": "any",
        "vanish": "never",
        "overlap": "penetrable",
        "stack": False,
    },
    "light": {
        "translate": True,
        "rotate": "any",
        "scale": True,
        "recolour": True,
        "appear": "any",
        "vanish": "any",
        "overlap": "penetrable",
        "stack": False,
    },
    "fluid": {
        "translate": True,
        "rotate": "none",
        "scale": True,
        "recolour": True,
        "appear": "any",
        "vanish": "any",
        "overlap": "merge",
        "stack": False,
    },
    "emissive_device": {
        "translate": False,
        "rotate": "none",
        "scale": False,
        "recolour": True,
        "appear": "any",
        "vanish": "any",
        "overlap": "forbid",
        "stack": False,
    },
    "structure": {
        "translate": False,
        "rotate": "none",
        "scale": False,
        "recolour": False,
        "appear": "never",
        "vanish": "never",
        "overlap": "forbid",
        "stack": False,
    },
}
# Kit member fallbacks: a layer class with no member of its own takes the nearest member whose
# outline it is (a dot is a small disc; a rect and a square are the same slab); never a member
# of a different outline (a pentagon is not a triangle).
KIT_MEMBER_FALLBACK: dict[str, tuple[str, ...]] = {
    "dot": ("disc",),
    "disc": ("dot",),
    "square": ("rect",),
    "rect": ("square",),
    "region": ("polygon",),
}


class RegistryError(ValueError):
    """A registry file or key the compiler cannot use."""


def file_sha256(path: Path) -> str:
    """Hash a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_registry_dir(directory: Path, schema: str, id_key: str) -> tuple[dict, dict[str, str]]:
    """Read every ``*.json`` in ``directory`` whose ``schema`` matches.

    Args:
        directory: The registry directory.
        schema: Required ``schema`` value.
        id_key: The field holding the entry's key (``key`` for objects, ``id`` for environments).

    Returns:
        ``(entries by key, sha256 by key)``; an absent directory yields two empty dicts.
    """
    entries: dict[str, dict[str, Any]] = {}
    hashes: dict[str, str] = {}
    if not directory.is_dir():
        return entries, hashes
    for path in sorted(directory.glob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            document = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as error:
            raise RegistryError(f"{path}: {error}") from error
        if not isinstance(document, dict) or document.get("schema") != schema:
            raise RegistryError(f"{path}: schema {document.get('schema')!r}, want {schema!r}")
        key = document.get(id_key)
        if not isinstance(key, str) or key != path.stem:
            raise RegistryError(f"{path}: {id_key} {key!r} does not match the file name")
        entries[key] = document
        hashes[key] = file_sha256(path)
    return entries, hashes


class Registries:
    """The object and environment registries, loaded lazily from two directories.

    Attributes:
        objects_dir: Directory of object descriptors.
        environments_dir: Directory of environment entries.
    """

    def __init__(
        self,
        objects_dir: Path | str | None = None,
        environments_dir: Path | str | None = None,
        *,
        objects: dict[str, dict[str, Any]] | None = None,
        environments: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self.objects_dir = Path(objects_dir) if objects_dir else DEFAULT_OBJECTS_DIR
        self.environments_dir = (
            Path(environments_dir) if environments_dir else DEFAULT_ENVIRONMENTS_DIR
        )
        self._objects = dict(objects) if objects is not None else None
        self._environments = dict(environments) if environments is not None else None
        self._object_sha: dict[str, str] = {}
        self._environment_sha: dict[str, str] = {}

    @property
    def objects(self) -> dict[str, dict[str, Any]]:
        """Object descriptors by key (loaded on first use)."""
        if self._objects is None:
            self._objects, self._object_sha = load_registry_dir(
                self.objects_dir, OBJECT_SCHEMA, "key"
            )
        return self._objects

    @property
    def environments(self) -> dict[str, dict[str, Any]]:
        """Environment entries by id (loaded on first use)."""
        if self._environments is None:
            self._environments, self._environment_sha = load_registry_dir(
                self.environments_dir, ENVIRONMENT_SCHEMA, "id"
            )
        return self._environments

    def object_sha(self, key: str) -> str | None:
        """sha256 of an object descriptor file (None for in-memory or synthesised entries)."""
        self.objects
        return self._object_sha.get(key)

    def environment_sha(self, env_id: str) -> str | None:
        """sha256 of an environment file (None for in-memory entries)."""
        self.environments
        return self._environment_sha.get(env_id)

    def has_object(self, key: str) -> bool:
        """True when ``key`` names a descriptor, a v1 archetype or a structure binding."""
        return (
            key in self.objects or key in V1_ARCHETYPE_KINDS or key in STRUCTURE_BINDING_ARCHETYPES
        )

    def object(self, key: str) -> dict[str, Any]:
        """A deep copy of the descriptor for ``key`` (synthesised for v1 names / structures).

        Raises:
            RegistryError: When nothing answers to ``key``.
        """
        entry = self.objects.get(key)
        if entry is not None:
            return copy.deepcopy(entry)
        if key in STRUCTURE_BINDING_ARCHETYPES:
            return synthesised_descriptor(
                key, "structure", STRUCTURE_BINDING_ARCHETYPES[key], source="structure_binding"
            )
        if key in V1_ARCHETYPE_KINDS:
            return synthesised_descriptor(key, V1_ARCHETYPE_KINDS[key], key, source="v1_archetype")
        raise RegistryError(f"object {key!r} is not in {self.objects_dir} (nor a v1 archetype)")

    def environment(self, env_id: str) -> dict[str, Any]:
        """A deep copy of the environment entry.

        Raises:
            RegistryError: When the id is unknown.
        """
        entry = self.environments.get(env_id)
        if entry is None:
            raise RegistryError(f"environment {env_id!r} is not in {self.environments_dir}")
        return copy.deepcopy(entry)


def synthesised_descriptor(key: str, kind: str, archetype: str, *, source: str) -> dict[str, Any]:
    """A descriptor for a v1 primitive or an environment structure binding.

    The primitive takes its footprint from the layer exactly as today, so its silhouette is the
    class itself (iou 1.0) from every camera; it has no real size, so it can never be a scale
    anchor, and it carries no contrast carrier.
    """
    any_class = {"class": "any", "iou": 1.0, "aspect": None}
    return {
        "schema": OBJECT_SCHEMA,
        "key": key,
        "name": key.replace("_", " "),
        "kind": kind,
        "build": {
            "kind": "param",
            "archetype": archetype,
            "recipe": f"v1 {archetype}",
            "features": [],
        },
        "footprint": {
            "top_down": dict(any_class),
            "oblique_low": dict(any_class),
            "side": dict(any_class),
        },
        "size_m": None,
        "height_ratio": None,
        "colour": {
            "colourable": True,
            "region": "whole",
            "visible_fraction": {"top_down": 1.0, "oblique_low": 1.0, "side": 1.0},
            "finish": "matte",
            "highlight_fraction": 0.0,
            "metallic": 0.0,
            "hues": "any",
            "white_ok": True,
            "black_ok": True,
            "pastel_ok": True,
            "contrast_carrier": "none",
        },
        "heading": "none",
        "symmetry": 0,
        "dynamics": {},
        "roles_ok": [],
        "envs": [],
        "frame_m": None,
        "measured": None,
        "provenance": {"source": source, "generated": False},
        "notes": "synthesised: no descriptor file",
        "synthesised": source,
    }


def apply_overrides(descriptor: dict[str, Any], overrides: Any) -> tuple[dict[str, Any], list[str]]:
    """Apply a card entry's dotted-path overrides to a copy of a descriptor.

    Args:
        descriptor: The descriptor (not modified).
        overrides: ``{"size_m.nominal": 0.10, "colour.finish": "matte"}``.

    Returns:
        ``(descriptor copy, problems)`` -- a path whose parent is not an object is a problem.
    """
    out = copy.deepcopy(descriptor)
    problems: list[str] = []
    if not isinstance(overrides, dict):
        return out, problems
    for path, value in overrides.items():
        parts = str(path).split(".")
        node: Any = out
        for part in parts[:-1]:
            if not isinstance(node, dict):
                break
            if node.get(part) is None:
                node[part] = {}
            node = node[part]
        if not isinstance(node, dict):
            problems.append(f"override {path!r}: parent is not an object")
            continue
        node[parts[-1]] = copy.deepcopy(value)
    return out, problems


def footprint_for(
    descriptor: dict[str, Any], camera: str, shape_class: str
) -> dict[str, Any] | None:
    """The descriptor's footprint entry for a camera (None = unusable from that camera).

    A kit's footprint may be keyed per member class (``{"top_down": {"disc": {...}}}``); an
    object's is one entry with ``class``, ``iou``, ``aspect``.
    """
    footprints = descriptor.get("footprint")
    if not isinstance(footprints, dict):
        return None
    entry = footprints.get(camera)
    if not isinstance(entry, dict):
        return None
    if "class" in entry or "iou" in entry:
        return entry
    member = entry.get(shape_class)
    return member if isinstance(member, dict) else None


def footprint_accepts(entry: dict[str, Any], shape_class: str) -> bool:
    """Whether a footprint entry's class covers the layer's shape class."""
    classes = split_shape_classes(entry.get("class"))
    if not classes or "any" in classes:
        return True
    return shape_class in classes


def kit_member_class(kit: dict[str, Any], shape_class: str) -> str | None:
    """The kit member class a layer's shape class resolves to (exact, else same outline)."""
    members = kit.get("members")
    if not isinstance(members, dict):
        return None
    if shape_class in members:
        return shape_class
    for fallback in KIT_MEMBER_FALLBACK.get(shape_class, ()):
        if fallback in members:
            return fallback
    return None


def resolve_kit_member(
    registries: Registries, kit: dict[str, Any], shape_class: str
) -> tuple[str, dict[str, Any]] | None:
    """Resolve a kit to the member object for one layer's shape class (SPEC 2.1).

    The member value names a registry object when one exists; otherwise the member inherits the
    kit (colour, size, envs, dynamics) with its own footprint class and, when the kit gives
    ``member_builds``, its own primitive.

    Returns:
        ``(member key, descriptor)`` or None when the kit has no member for that class.
    """
    member_class = kit_member_class(kit, shape_class)
    if member_class is None:
        return None
    member_key = str(kit["members"][member_class])
    if registries.has_object(member_key) and member_key not in V1_ARCHETYPE_KINDS:
        return member_key, registries.object(member_key)
    member = copy.deepcopy(kit)
    member["key"] = member_key
    member["kind"] = str(kit.get("member_kind") or "flat_item")
    member["members"] = None
    builds = kit.get("member_builds") if isinstance(kit.get("member_builds"), dict) else {}
    archetype = str(builds.get(member_class) or (kit.get("build") or {}).get("archetype") or "tile")
    member["build"] = {**(kit.get("build") or {}), "archetype": archetype}
    footprints: dict[str, Any] = {}
    for camera in CAMERAS:
        entry = footprint_for(kit, camera, member_class)
        if entry is None:
            footprints[camera] = None
        else:
            footprints[camera] = {**entry, "class": entry.get("class") or member_class}
    member["footprint"] = footprints
    member["kit"] = str(kit["key"])
    return member_key, member


def dynamics_of(descriptor: dict[str, Any]) -> dict[str, Any]:
    """The descriptor's dynamics with the kind defaults filled in."""
    kind = str(descriptor.get("kind") or "solid")
    out = dict(DYNAMICS_DEFAULTS.get(kind, DYNAMICS_DEFAULTS["solid"]))
    given = descriptor.get("dynamics")
    if isinstance(given, dict):
        out.update({k: v for k, v in given.items() if v is not None})
    return out


def roughness_for(descriptor: dict[str, Any]) -> float:
    """Principled roughness of a parametric object from its finish (build.roughness wins)."""
    build = descriptor.get("build") or {}
    if isinstance(build.get("roughness"), (int, float)):
        return float(build["roughness"])
    finish = str((descriptor.get("colour") or {}).get("finish") or "matte")
    return FINISH_ROUGHNESS.get(finish, FINISH_ROUGHNESS["matte"])


def structure_binding_names(environment: dict[str, Any]) -> dict[str, str]:
    """``binding name -> shape pattern`` for an environment's structure bindings."""
    out: dict[str, str] = {}
    bindings = environment.get("structure_bindings")
    if isinstance(bindings, dict):
        for pattern, name in bindings.items():
            if isinstance(name, str) and name:
                out[name] = str(pattern)
    return out


# ============================================================================ card v2


def validate_card_v2(card: Any, registries: Registries, path: Path | None = None) -> CardReport:
    """Validate a ``bench500-card/v2`` card against the registries (SPEC 2.2, 7).

    Failures: schema; family id; required strings; view; plugin; elements (ids, roles as
    strings, answer_bearing booleans); domains (index contiguous from 0, keys prefixed and
    unique, camera in vocabulary and compatible with the view, environment id known, surface
    in {D, P, C, auto} and offered by the environment, element_map entries naming an element
    once with an object or kit key the registry knows, colour_rule in vocabulary and never
    ``free`` on an answer-bearing element, exactly one ``scale_anchor`` when a sized object is
    bound, a kit covering every class its element's union names, structure_map keys naming
    elements and values naming the environment's structure bindings, distinctness by
    environment + surface within the card).

    Args:
        card: Parsed JSON document.
        registries: Object / environment registries.
        path: File the card came from (its stem must equal the family).

    Returns:
        The report.
    """
    stem = path.stem if path is not None else ""
    report = CardReport(path=str(path) if path else "", family=stem)
    fail = report.failures.append
    warn = report.warnings.append
    if not isinstance(card, dict):
        fail("card is not a JSON object")
        return report
    if card.get("schema") != CARD_SCHEMA_V2:
        fail(f"schema is {card.get('schema')!r}, want {CARD_SCHEMA_V2!r}")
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
    view = card.get("view")
    if view not in CAMERAS_FOR_VIEW:
        fail(f"view {view!r} not in {sorted(CAMERAS_FOR_VIEW)}")
    plugin = card.get("plugin")
    if not isinstance(plugin, dict) or not isinstance(plugin.get("needed"), bool):
        fail("plugin must be an object with a boolean 'needed'")

    elements = card.get("elements")
    element_ids: dict[str, dict[str, Any]] = {}
    if not isinstance(elements, list) or not elements:
        fail("elements must be a non-empty list")
        elements = []
    for position, element in enumerate(elements):
        if not isinstance(element, dict) or not isinstance(element.get("id"), str):
            fail(f"elements[{position}] is not an object with an id")
            continue
        if element["id"] in element_ids:
            fail(f"element id {element['id']!r} is duplicated")
        element_ids[element["id"]] = element
        if not isinstance(element.get("answer_bearing"), bool):
            fail(f"element {element['id']!r} answer_bearing must be a boolean")

    domains = card.get("domains")
    if not isinstance(domains, list) or not domains:
        fail("domains must be a non-empty list")
        return report
    indexes = [d.get("index") for d in domains if isinstance(d, dict)]
    if sorted(i for i in indexes if isinstance(i, int) and not isinstance(i, bool)) != list(
        range(len(domains))
    ):
        fail(f"domain indexes {indexes}, want each of 0..{len(domains) - 1} exactly once")
    prefix = key_prefix(family) if family else ""
    seen_keys: set[str] = set()
    seen_stagings: dict[tuple[str, str], Any] = {}
    for position, domain in enumerate(domains):
        if not isinstance(domain, dict):
            fail(f"domains[{position}] is not an object")
            continue
        key = domain.get("key")
        label = f"domain {domain.get('index', position)} ({key})"
        if not isinstance(key, str) or not key:
            fail(f"domain {domain.get('index', position)} has no key")
        else:
            if key in seen_keys:
                fail(f"{label} key is duplicated within the card")
            seen_keys.add(key)
            if prefix and not key.startswith(prefix):
                fail(f"{label} key is not prefixed with {prefix!r}")
            elif prefix and not KEY_BODY.fullmatch(key[len(prefix) :] or "-"):
                fail(f"{label} key body must be lowercase [a-z0-9_] after {prefix!r}")
        camera = domain.get("camera")
        if camera not in CAMERAS:
            fail(f"{label} camera {camera!r} not in {sorted(CAMERAS)}")
        elif view in CAMERAS_FOR_VIEW and camera not in CAMERAS_FOR_VIEW[view]:
            fail(f"{label} camera {camera!r} is incompatible with view {view!r}")
        env_id = domain.get("environment")
        environment: dict[str, Any] | None = None
        if not isinstance(env_id, str) or not env_id:
            fail(f"{label} has no environment")
        else:
            try:
                environment = registries.environment(env_id)
            except RegistryError as error:
                fail(f"{label} {error}")
        surface = domain.get("surface")
        if surface not in SURFACE_CLASSES:
            fail(f"{label} surface {surface!r} not in {sorted(SURFACE_CLASSES)}")
        elif environment is not None and surface != "auto":
            offered = environment.get("surface") or {}
            if surface not in offered:
                fail(f"{label} surface {surface!r} is not offered by {env_id!r}")
        if environment is not None and isinstance(camera, str):
            views = environment.get("views") or []
            if views and camera not in views:
                fail(f"{label} camera {camera!r} is not offered by {env_id!r} ({views})")
        staging = (str(env_id), str(surface))
        if staging in seen_stagings:
            fail(
                f"{label} repeats domain {seen_stagings[staging]}'s environment + surface "
                f"{staging}; two domains may not share both"
            )
        seen_stagings.setdefault(staging, domain.get("index", position))

        element_map = domain.get("element_map")
        if not isinstance(element_map, list):
            fail(f"{label} element_map must be a list")
            continue
        mapped: set[str] = set()
        anchors = 0
        sized_bound = False
        for entry_pos, entry in enumerate(element_map):
            if not isinstance(entry, dict):
                fail(f"{label} element_map[{entry_pos}] is not an object")
                continue
            element_id = entry.get("element")
            where = f"{label} element_map[{entry_pos}] ({element_id})"
            element = element_ids.get(element_id or "")
            if element is None:
                fail(f"{where} element does not resolve to an element id")
                element = {}
            elif element_id in mapped:
                fail(f"{where} element is mapped twice in one domain")
            else:
                mapped.add(element_id)
            object_key, kit_key = entry.get("object"), entry.get("kit")
            if bool(object_key) == bool(kit_key):
                fail(f"{where} needs exactly one of 'object' or 'kit'")
            descriptor: dict[str, Any] | None = None
            if isinstance(object_key, str) and object_key:
                if not registries.has_object(object_key):
                    fail(f"{where} object {object_key!r} is not in the registry")
                else:
                    descriptor = registries.object(object_key)
                    if descriptor.get("kind") == "kit":
                        fail(f"{where} {object_key!r} is a kit; bind it with 'kit'")
            if isinstance(kit_key, str) and kit_key:
                if kit_key not in registries.objects:
                    fail(f"{where} kit {kit_key!r} is not in the registry")
                else:
                    descriptor = registries.object(kit_key)
                    if descriptor.get("kind") != "kit":
                        fail(f"{where} {kit_key!r} is not a kit")
                    else:
                        classes = split_shape_classes(element.get("shape_class"))
                        missing = [c for c in classes if kit_member_class(descriptor, c) is None]
                        if missing:
                            fail(f"{where} kit {kit_key!r} has no member for {missing}")
            rule = entry.get("colour_rule", "keep_hue")
            if rule not in COLOUR_RULES:
                fail(f"{where} colour_rule {rule!r} not in {sorted(COLOUR_RULES)}")
            elif rule == "free" and element.get("answer_bearing") is True:
                fail(f"{where} colour_rule 'free' on an answer-bearing element")
            if entry.get("scale_anchor") is True:
                anchors += 1
                if descriptor is not None and not isinstance(descriptor.get("size_m"), dict):
                    fail(f"{where} is the scale anchor but its object has no size_m")
            if descriptor is not None:
                kind = descriptor.get("kind")
                member_kind = descriptor.get("member_kind") if kind == "kit" else kind
                if (member_kind or "flat_item") in SIZED_KINDS:
                    sized_bound = True
            overrides = entry.get("overrides")
            if overrides is not None and not isinstance(overrides, dict):
                fail(f"{where} overrides must be an object")
            pose = entry.get("pose_deg")
            if pose is not None and not isinstance(pose, (int, float)):
                fail(f"{where} pose_deg must be a number or null")
        if sized_bound and anchors != 1:
            fail(
                f"{label} binds a solid/flat_item and must carry exactly one "
                f"scale_anchor (has {anchors})"
            )
        elif not sized_bound and anchors > 1:
            fail(f"{label} carries {anchors} scale anchors")
        structure_map = domain.get("structure_map")
        if structure_map is None:
            structure_map = {}
        if not isinstance(structure_map, dict):
            fail(f"{label} structure_map must be an object (element -> structure binding)")
        elif environment is not None:
            names = structure_binding_names(environment)
            for element_id, name in structure_map.items():
                if element_id not in element_ids:
                    fail(f"{label} structure_map names unknown element {element_id!r}")
                elif element_id in mapped:
                    fail(f"{label} structure_map element {element_id!r} is also in element_map")
                if not isinstance(name, str) or name not in names:
                    fail(
                        f"{label} structure_map {element_id!r} -> {name!r} is not one of "
                        f"{env_id}'s structure_bindings {sorted(names)}"
                    )
        for element_id, element in element_ids.items():
            if (
                element.get("answer_bearing") is True
                and element_id not in mapped
                and element_id not in (structure_map if isinstance(structure_map, dict) else {})
            ):
                warn(f"{label} does not map answer-bearing element {element_id!r}")
        for legacy in ("world", "world_category", "setting", "ground", "dressing", "affordance"):
            if legacy in domain:
                warn(f"{label} carries v1 field {legacy!r}; the registry owns it in v2")
    return report
