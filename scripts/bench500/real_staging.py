#!/usr/bin/env python3
"""Staging helpers for the real-v2 compile path: objects, surfaces, lighting, carriers.

Everything ``real_compile.compile_domain_v2`` needs to turn a card entry into a descriptor
(``resolve_entry``), a registry surface class into a ground (``resolve_surface``), the
registry's lighting hints into an HDRI (``choose_hdri_v2``), a mark's contrast carrier into
geometry the engine can build (``carrier_block``) and the registry's drop rules into decisions
(``apply_drop_rules``). Pure functions over dicts; the refusal bookkeeping stays in
``real_compile``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import compile_plans as cp
import presentation as pr
import real_registry as rr

# A chromatic surface exists only where the registry names one and binds only when the
# predictor clears every answer element; otherwise the registry's P then D alternative (SPEC
# D4, 2.3: the 8-ball on green cloth falls back to ivory felt).
SURFACE_FALLBACK_ORDER: dict[str, tuple[str, ...]] = {"C": ("P", "D"), "P": ("D",), "D": ("P",)}
# Kinds whose bodies the contrast predictor must clear as bodies (SPEC 4.2 blocked_contrast).
BODY_KINDS: frozenset[str] = frozenset({"solid", "flat_item", "fluid", "emissive_device"})
# A rim carrier is 1-2 stroke widths of the opposite lightness, part of the mark's own pass
# (SPEC 4.3); rounded up to the presentation's halo minimum so it survives 4:2:0 chroma.
CARRIER_RIM_STROKES = 1.5


class CompileError(cp.CompileError):
    """A v2 card or registry the compiler cannot use."""


# ============================================================================ records


@dataclass
class Resolved:
    """A card element_map (or structure_map) entry resolved to one object for one layer.

    Attributes:
        element: Card element id.
        entry: The card entry.
        key: Object key (a kit's member key for kits).
        kit: Kit key when bound through a kit.
        descriptor: The descriptor with the entry's overrides applied.
        kind: Object kind.
        base_archetype: The v1 primitive the object is built on.
        archetype: What the plan writes (``proc:<key>``, the v1 name, or ``model:<id>``).
        structure: True for an environment structure binding.
        problems: Override paths that could not be applied.
    """

    element: str
    entry: dict[str, Any]
    key: str
    kit: str | None
    descriptor: dict[str, Any]
    kind: str
    base_archetype: str
    archetype: str
    structure: bool
    problems: list[str] = field(default_factory=list)


def archetype_name(descriptor: dict[str, Any], key: str) -> str:
    """The plan ``archetype`` for a descriptor (SPEC D1)."""
    build = descriptor.get("build") or {}
    if descriptor.get("synthesised") == "v1_archetype":
        return key
    if build.get("kind") == "model":
        return f"{rr.MODEL_PREFIX}{build.get('asset_id') or key}"
    return f"{rr.PROC_PREFIX}{key}"


def resolve_entry(
    registries: rr.Registries,
    entry: dict[str, Any],
    element: dict[str, Any],
    shape_class: str,
    *,
    structure: bool = False,
) -> Resolved:
    """Resolve one card entry for one layer (kits resolve per the layer's shape class).

    Raises:
        CompileError: When the entry names nothing the registry knows.
    """
    element_id = str(entry.get("element") or element.get("id"))
    kit_key = entry.get("kit")
    try:
        if isinstance(kit_key, str) and kit_key:
            kit = registries.object(kit_key)
            member = rr.resolve_kit_member(registries, kit, shape_class)
            if member is None:
                raise CompileError(
                    f"kit {kit_key!r} has no member for a {shape_class} layer of {element_id}"
                )
            key, descriptor = member
        else:
            key = str(entry.get("object") or "")
            descriptor = registries.object(key)
            kit_key = None
    except rr.RegistryError as error:
        raise CompileError(str(error)) from error
    descriptor, problems = rr.apply_overrides(descriptor, entry.get("overrides"))
    kind = str(descriptor.get("kind") or "solid")
    base = str((descriptor.get("build") or {}).get("archetype") or "extruded_slab")
    return Resolved(
        element=element_id,
        entry=entry,
        key=key,
        kit=kit_key,
        descriptor=descriptor,
        kind=kind,
        base_archetype=base,
        archetype=archetype_name(descriptor, key),
        structure=structure,
        problems=problems,
    )


# ============================================================================ surfaces


def resolve_surface(
    environment: dict[str, Any],
    surface_class: str,
    pbr_by_name: dict[str, dict[str, Any]],
    m_per_unit: float,
) -> tuple[cp.MaterialChoice, dict[str, Any]]:
    """The play surface of one class from the registry (SPEC 3.1).

    A scan is scaled uniformly to the registry's ``value_target_l`` (its own hue kept); a scan
    more than one stop from its class (gain outside x0.5..x2) is replaced by the flat colour
    at that lightness. ``tile_world = tile_m / m_per_unit`` so the scan is life-size at the
    domain's scale.

    Args:
        environment: Registry entry.
        surface_class: ``D``, ``P`` or ``C``.
        pbr_by_name: Asset-index PBR entries.
        m_per_unit: Metres per world unit (from the scale anchor).

    Returns:
        ``(choice, report)``.
    """
    spec = (environment.get("surface") or {}).get(surface_class)
    if not isinstance(spec, dict):
        raise CompileError(f"{environment.get('id')} offers no surface class {surface_class!r}")
    roughness = float(spec.get("roughness", 0.6))
    target_l = spec.get("value_target_l")
    tile_m = spec.get("tile_m")
    tile_world = cp.r3(float(tile_m) / m_per_unit) if tile_m and m_per_unit > 0 else None
    entry = pbr_by_name.get(str(spec.get("pbr") or ""))
    report: dict[str, Any] = {
        "surface_class": surface_class,
        "value_target_l": target_l,
        "normal_from": spec.get("normal_from"),
        "variation": spec.get("variation"),
        "chroma_max": spec.get("chroma_max"),
    }
    if entry is not None and target_l is not None:
        albedo = entry["albedo_linear"]
        target_y = cp.luminance_linear(cp.rgb_to_linear(pr.neutral_at_lightness(float(target_l))))
        factor = target_y / max(cp.luminance_linear(albedo), 1e-6)
        if 0.5 <= factor <= 2.0:
            tint = [cp.r4(factor)] * 3
            expected = cp.linear_to_rgb([a * factor for a in albedo])
            choice = cp.MaterialChoice(
                entry["name"], expected, tint, expected, cp.r3(roughness), tile_world,
                note=f"{entry['name']} scaled x{factor:.2f} to L* {float(target_l):g}",
            )  # fmt: skip
            report["tint_gain"] = cp.r3(factor)
            return choice, report
        report["tint_gain"] = cp.r3(factor)
        report["replaced_scan"] = entry["name"]
    if isinstance(spec.get("rgb"), (list, tuple)) and len(spec["rgb"]) == 3:
        rgb = [int(round(c)) for c in spec["rgb"]]
    elif target_l is not None:
        rgb = pr.neutral_at_lightness(float(target_l))
    else:
        raise CompileError(f"surface {surface_class} of {environment.get('id')} names no colour")
    note = "flat colour" + (
        f" (scan {report['replaced_scan']} is more than one stop from L* {target_l})"
        if "replaced_scan" in report
        else ""
    )
    choice = cp.MaterialChoice(None, rgb, None, rgb, cp.r3(roughness), None, note=note)
    return choice, report


def surface_candidates(environment: dict[str, Any], requested: str) -> list[str]:
    """The requested class followed by its registry fallbacks (SPEC 4.2 blocked_contrast)."""
    surface = environment.get("surface") or {}
    offered = [c for c in ("D", "P", "C") if isinstance(surface.get(c), dict)]
    if requested == "auto":
        return [c for c in ("D", "P") if c in offered]
    out = [requested] if requested in offered else []
    out += [c for c in SURFACE_FALLBACK_ORDER.get(requested, ()) if c in offered and c not in out]
    return out


# ============================================================================ helpers


def colour_target(layer: cp.Layer, rule: str, kind: str) -> tuple[list[int], str]:
    """The colour a body is built in (the v1 dark-solid floor applies to opaque bodies)."""
    target = list(layer.rgb)
    if (
        rule == "keep_hue"
        and kind in BODY_KINDS
        and cp.hsv(layer.rgb)[1] < cp.ACHROMATIC_SATURATION
        and cp.lightness(layer.rgb) < cp.DARK_SOLID_MIN_L
    ):
        return cp.with_lightness(layer.rgb, cp.DARK_SOLID_MIN_L), (
            f"black lifted to L* {cp.DARK_SOLID_MIN_L:g}"
        )
    return target, ""


def height_world_for(resolved: Resolved, footprint: float) -> tuple[str, float]:
    """World height from the descriptor's ``height_ratio`` (v1 rule for synthesised objects)."""
    base = resolved.base_archetype
    if resolved.kind in ("mark", "light") or base in ("decal_paint", "decal_print"):
        return "flat", 0.0
    ratio = resolved.descriptor.get("height_ratio")
    if isinstance(ratio, (int, float)):
        height = float(ratio) * footprint
        return "height_ratio", cp.r4(min(max(height, cp.HEIGHT_RANGE[0]), cp.HEIGHT_RANGE[1]))
    return cp.height_for(base, None, footprint)


def hue_allowed(descriptor: dict[str, Any], rgb: list[int]) -> tuple[bool, str]:
    """Whether a descriptor's ``colour.hues`` / white_ok / black_ok admit a target colour."""
    colour = descriptor.get("colour") or {}
    h, s, v = cp.hsv(rgb)
    achromatic = s < cp.ACHROMATIC_SATURATION
    if achromatic:
        if v >= 0.85 and colour.get("white_ok") is False:
            return False, "white target on an object whose white_ok is false"
        if v <= 0.25 and colour.get("black_ok") is False:
            return False, "black target on an object whose black_ok is false"
        return True, ""
    hues = colour.get("hues", "any")
    if hues == "achromatic":
        return False, "chromatic target on an achromatic-only object"
    if isinstance(hues, list) and hues:
        for pair in hues:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                continue
            lo, hi = float(pair[0]) % 360.0, float(pair[1]) % 360.0
            inside = lo <= h <= hi if lo <= hi else (h >= lo or h <= hi)
            if inside:
                return True, ""
        return False, f"hue {h:.0f} deg outside the object's hue ranges {hues}"
    if s < 0.35 and v > 0.7 and colour.get("pastel_ok") is False:
        return False, "pastel target on an object whose pastel_ok is false"
    return True, ""


def carrier_block(
    kind: str,
    rgb: list[int],
    ground_rgb: list[int],
    stroke_px: float | None,
    width: int,
    height: int,
) -> dict[str, Any]:
    """A rim carrier for a mark: 1-2 stroke widths of the opposite lightness (SPEC 4.3)."""
    long_side = max(width, height)
    stroke = float(stroke_px) if stroke_px else 1.0
    px = max(pr.MARK_HALO_MIN_PX, int(round(CARRIER_RIM_STROKES * stroke)))
    px = max(px, int(round(pr.MARK_HALO_FRAC * long_side)))
    ground_l = pr.lightness(ground_rgb)
    rim = list(pr.HALO_LIGHT_RGB if ground_l < 50.0 else pr.HALO_DARK_RGB)
    return {"kind": kind, "rgb": rim, "px": int(px), "pass": "mark"}


def parse_drop_rule(rule: Any) -> tuple[float, float] | None:
    """``answer_hue_within_deg:[220,20]`` -> (centre, tolerance)."""
    if isinstance(rule, dict):
        pair = rule.get("when_answer_hue_within_deg")
    elif isinstance(rule, str) and rule.startswith("answer_hue_within_deg:"):
        body = rule.split(":", 1)[1].strip().strip("[]")
        try:
            pair = [float(x) for x in body.split(",")]
        except ValueError:
            return None
    else:
        return None
    if isinstance(pair, (list, tuple)) and len(pair) == 2:
        return float(pair[0]), float(pair[1])
    return None


def apply_drop_rules(
    items: list[dict[str, Any]], env_rules: list[dict[str, Any]], answer_hues: list[float]
) -> list[dict[str, Any]]:
    """Copy frame-kit / prop items with the registry's drop rules decided (SPEC 3.1)."""
    out: list[dict[str, Any]] = []
    for item in items:
        copy_item = dict(item)
        rule = parse_drop_rule(item.get("drop_rule"))
        name = str(item.get("note") or item.get("model") or item.get("type") or "")
        for env_rule in env_rules:
            if isinstance(env_rule, dict) and str(env_rule.get("item") or "") in name:
                rule = rule or parse_drop_rule(env_rule)
        dropped = None
        if rule is not None:
            centre, tolerance = rule
            hit = [h for h in answer_hues if cp.hue_distance(h, centre) <= tolerance]
            if hit:
                dropped = f"answer hue {hit[0]:.0f} within {tolerance:g} deg of {centre:g}"
        copy_item["dropped"] = dropped
        out.append(copy_item)
    return out


def choose_hdri_v2(
    environment: dict[str, Any],
    domain: dict[str, Any],
    hdris: list[dict[str, Any]],
    seed: int,
    colour_answer: bool,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """An environment map from the registry's hints (seeded among those the index has).

    Warm maps are skipped unless the registry allows them and the family has no colour answer
    (SPEC 3.1). A card ``lighting.hdri_hint`` override goes first. With no hint in the index the
    v1 tag scorer decides from the same words.
    """
    lighting = environment.get("lighting") or {}
    override = (domain.get("lighting") or {}).get("hdri_hint")
    hints = ([str(override)] if override else []) + [str(h) for h in lighting.get("hdri_hints", [])]
    warm_ok = bool(lighting.get("warm_ok")) and not colour_answer
    by_stem = {str(e.get("stem") or e["name"].split("_2k")[0]): e for e in hdris}
    available = []
    for hint in hints:
        entry = by_stem.get(hint.replace(" ", "_").lower())
        if entry is None:
            continue
        if "warm" in set(entry.get("tags", [])) and not warm_ok:
            continue
        if entry not in available:
            available.append(entry)
    report = {"hints": hints, "warm_ok": warm_ok, "candidates": [e["name"] for e in available]}
    if available:
        pick = cp.sub_rng(seed, "hdri").choice(sorted(available, key=lambda e: e["name"]))
        report["score"] = None
        report["wanted"] = hints
        return pick, report
    pseudo = {
        "lighting": {
            "hdri_hint": hints[0] if hints else "",
            "time": str(lighting.get("time") or ""),
            "mood": "",
        },
        "world": str(environment.get("id") or ""),
        "setting": str(environment.get("place") or ""),
    }
    entry, tag_report = cp.choose_hdri(pseudo, hdris, cp.sub_rng(seed, "hdri"))
    report.update(tag_report)
    report["fallback"] = "tag scorer"
    return entry, report
