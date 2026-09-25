#!/usr/bin/env python3
"""The real-v2 compile path: card v2 + state + registries -> plans (SPEC sections 2-4, 7).

``compile_plans.compile_sample`` dispatches here when a card carries schema
``bench500-card/v2``. The v1 binding stage (``compile_plans.bind_layers``: which layer is which
element) is reused byte for byte; what changes is HOW each bound layer is built and WHERE:

* the card binds an **object key** (or a kit) instead of an archetype + material hint; the
  plan writes ``archetype = proc:<key>`` (or the bare v1 name, or ``model:<asset_id>``) and
  ``base_archetype``, the v1 primitive the object is composed on (SPEC D1, D15);
* the domain names an **environment** and a **surface class** instead of free-text ground
  words; the registry supplies surfaces, board, frame kit, props and lighting (SPEC 3);
* the **scale anchor** fixes metres per pixel from one real object (SPEC D6, 2.3);
* the **contrast predictor** clears every answer element against the surface under the plan's
  exposure, downgrading the surface class before refusing (SPEC 4.2, 4.3);
* the **dynamics / heading / occlusion / footprint / carrier** checks refuse a staging the
  state contradicts, each with its predicted numbers (SPEC 4.2).

A refused domain is still written as a plan with a ``blocked_*`` status and a ``refusals``
list, so the engine refuses it (only ``ready`` renders), ``run_shard`` records it as
``not_renderable`` and the compile report lists every refusal with its numbers.
"""

from __future__ import annotations

import logging
import statistics
from dataclasses import dataclass, field
from typing import Any

import compile_plans as cp
import presentation as pr
import real_predict as rp
import real_registry as rr
from real_staging import (
    BODY_KINDS,
    CompileError,
    Resolved,
    apply_drop_rules,
    carrier_block,
    choose_hdri_v2,
    colour_target,
    height_world_for,
    hue_allowed,
    resolve_entry,
    resolve_surface,
    surface_candidates,
)

logger = logging.getLogger(__name__)

COMPILER_VERSION = "real_compile/1"
# First refusal in this order names the plan status; every refusal is listed in ``refusals``.
STATUS_PRECEDENCE: tuple[str, ...] = (
    "blocked_footprint",
    "blocked_scale",
    "blocked_dynamics",
    "blocked_heading",
    "blocked_occlusion",
    "blocked_contrast",
    "blocked_carrier",
)
# The colour gate reads an achromatic target (state colour Lab chroma <= 20) on chroma alone, never
# hue, so only a chromatic keep_hue body is hue-gated and forbids a chromatic ground (SPEC 4.2
# blocked_footprint; the 8-ball on green cloth of SPEC 2.3 is achromatic and legal).
ACHROMATIC_TARGET_CHROMA = 20.0
# A layer whose footprint is below this share of its element's median footprint is detail of the
# object (a chip of a piece, a rim the state split off), not an instance of it: it is built, but
# not scale- or footprint-checked. MEASURED on G-3/00000: s0 is a 15 px static orange sliver
# bound to the 72-116 px orange squares.
DETAIL_FOOTPRINT_FRACTION = 0.25
# A projected / LED mark reads only on a dark ground (object vocabulary section 9: light objects
# need L* < 30); on a pale one the emissive ink is a pale smear.
LIGHT_MAX_GROUND_L = 30.0
FRONT_HEADINGS: frozenset[str] = frozenset({"front"})


# ============================================================================ records


@dataclass
class Refusal:
    """One compile-time refusal with the numbers that decided it (SPEC 4.2, 5).

    Attributes:
        status: The plan status this refusal implies.
        rule: Short rule name (``contrast``, ``scale_frame_m``, ``dynamics_appear`` ...).
        element: Card element, when the refusal is about one.
        layer: State layer, when the refusal is about one.
        predicted: The measured / predicted numbers.
        note: One sentence for the review sheet.
    """

    status: str
    rule: str
    element: str | None
    layer: str | None
    predicted: dict[str, Any] = field(default_factory=dict)
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {
            "status": self.status,
            "rule": self.rule,
            "element": self.element,
            "layer": self.layer,
            "predicted": self.predicted,
            "note": self.note,
        }


# ============================================================================ domain


def compile_domain_v2(
    card: dict[str, Any],
    state: dict[str, Any],
    domain: dict[str, Any],
    layers: list[cp.Layer],
    index: dict[str, Any],
    registries: rr.Registries,
    *,
    state_ref: str,
    status: str,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    """Compile one v2 domain's plan.

    Args:
        card: Validated v2 card.
        state: Parsed state.
        domain: The card domain.
        layers: The state's layers.
        index: Parsed asset index.
        registries: Object / environment registries.
        state_ref: State path written into the plan.
        status: Sample status (``ready`` / ``needs_plugin``); a refusal overrides it.
        provenance: Input hashes.

    Returns:
        The plan document.
    """
    family, sample = card["family"], str(state["sample"])
    key = str(domain["key"])
    seed = cp.domain_seed(family, sample, key)
    width, height = int(state["width"]), int(state["height"])
    k_world = cp.WORLD_SIDE / max(width, height)
    camera_mode = str(domain.get("camera") or card.get("view") or "top_down")
    try:
        environment = registries.environment(str(domain.get("environment")))
    except rr.RegistryError as error:
        raise CompileError(str(error)) from error
    pbrs = list(index.get("pbr", []))
    pbr_by_name = {e["name"]: e for e in pbrs}
    stage = cp.bind_layers(card, state, layers)
    elements, element_by_id = stage.elements, stage.element_by_id
    layer_by_id, facts = stage.layer_by_id, rp.track_facts(state)
    warnings: list[str] = list(stage.warnings)
    refusals: list[Refusal] = []
    mapping = {
        str(m["element"]): m for m in domain.get("element_map", []) or [] if isinstance(m, dict)
    }
    structure_map = (
        domain.get("structure_map") if isinstance(domain.get("structure_map"), dict) else {}
    )
    frames_total = int(state.get("frames", 1))

    # --- 1. resolve every bound layer to an object ---------------------------------------
    resolved: dict[str, Resolved] = {}
    for layer in layers:
        match = stage.matches.get(layer.id)
        if match is None:
            continue
        element = element_by_id[match.element_id]
        entry = mapping.get(match.element_id)
        structure = False
        if entry is None and match.element_id in structure_map:
            entry = {
                "element": match.element_id,
                "object": str(structure_map[match.element_id]),
                "colour_rule": "free",
            }
            structure = True
        if entry is None:
            continue
        resolved[layer.id] = resolve_entry(
            registries, entry, element, layer.shape_class, structure=structure
        )
        for problem in resolved[layer.id].problems:
            warnings.append(f"{match.element_id}: {problem}")

    # detail layers (see DETAIL_FOOTPRINT_FRACTION)
    element_footprints: dict[str, list[float]] = {}
    for layer in layers:
        res = resolved.get(layer.id)
        if res is not None and not layer.fragment and layer.id not in stage.absorbed:
            element_footprints.setdefault(res.element, []).append(layer.footprint_px)
    detail: set[str] = set()
    for layer in layers:
        res = resolved.get(layer.id)
        if res is None or layer.fragment:
            continue
        median = statistics.median(element_footprints.get(res.element, [layer.footprint_px]))
        if layer.footprint_px < DETAIL_FOOTPRINT_FRACTION * median:
            detail.add(layer.id)

    # --- 2. scale anchor (SPEC D6, 2.3) --------------------------------------------------------
    anchor_entry = next((m for m in mapping.values() if m.get("scale_anchor") is True), None)
    anchor_layers = [
        layer
        for layer in layers
        if layer.id in resolved
        and anchor_entry is not None
        and resolved[layer.id].element == anchor_entry.get("element")
        and not layer.fragment
        and layer.id not in detail
        and layer.id not in stage.absorbed
    ]
    env_scale = environment.get("scale") or {}
    if anchor_entry is not None and anchor_layers:
        anchor_res = resolved[anchor_layers[0].id]
        size_m = anchor_res.descriptor.get("size_m") or {}
        scale = rp.anchor_scale(
            str(anchor_entry["element"]),
            anchor_res.key,
            float(size_m.get("nominal", 0.0)),
            [layer.footprint_px for layer in anchor_layers],
            width,
            height,
        )
    else:
        scale = rp.nominal_scale(
            float(env_scale.get("m_per_unit_nominal", 1.0)), cp.WORLD_SIDE, width, height
        )
        if anchor_entry is not None:
            warnings.append(
                f"scale anchor {anchor_entry.get('element')} binds no layer; environment nominal"
            )
    m_per_unit = scale.metres_per_px / k_world
    env_frame = env_scale.get("frame_m")

    # --- 3. bindings --------------------------------------------------------------------------
    downgrades: dict[str, list[str]] = {}
    bindings: list[dict[str, Any]] = []
    bound_sizes: dict[str, list[float]] = {}
    for layer in layers:
        match = stage.matches.get(layer.id)
        fp = cp.footprint_world(layer, state)
        res = resolved.get(layer.id)
        if match is None or res is None:
            if match is None:
                solid = stage.fallback_solids.get(layer.id)
                if solid is not None:
                    fallback_rule, fallback_height = cp.height_for(solid, None, fp)
                    description = (
                        f"unbound moving {layer.shape_class} built as a {solid} in its own colour"
                    )
                else:
                    fallback_rule, fallback_height = "flat", 0.0
                    description = (
                        f"detail of {stage.absorbed[layer.id]}; not built"
                        if layer.id in stage.absorbed
                        else "unbound layer painted in its own colour"
                    )
                archetype, element_id, role = solid or "decal_paint", None, None
                answer = stage.answer_bearing[layer.id]
                match_dict = None
            else:
                element = element_by_id[match.element_id]
                archetype, element_id, role = "decal_paint", match.element_id, element.get("role")
                fallback_rule, fallback_height = "flat", 0.0
                description = f"{match.element_id} is not mapped in this domain"
                answer = element.get("answer_bearing") is True
                match_dict = match.to_dict()
                warnings.append(f"element {match.element_id} bound but unmapped; decal fallback")
            bindings.append(
                {
                    "layer": layer.id,
                    "kind": layer.kind,
                    "element": element_id,
                    "role": role,
                    "answer_bearing": answer,
                    "shape_class": layer.shape_class,
                    "archetype": archetype,
                    "base_archetype": archetype,
                    "object": None,
                    "object_kind": "solid" if stage.fallback_solids.get(layer.id) else "mark",
                    "kit": None,
                    "description": description,
                    "pbr": None,
                    "base_rgb": layer.rgb,
                    "tint_linear": None,
                    "expected_rgb": layer.rgb,
                    "colour_rule": "keep_hue",
                    "roughness": cp.FALLBACK_SOLID_ROUGHNESS
                    if stage.fallback_solids.get(layer.id)
                    else cp.DEFAULT_ROUGHNESS,
                    "tile_world": None,
                    "uv_scale": None,
                    "height_rule": fallback_rule,
                    "height_world": fallback_height,
                    "footprint_world": cp.r4(fp),
                    "size_m": None,
                    "pass_index": stage.pass_index[layer.id],
                    "build": layer.id not in stage.absorbed,
                    "absorbed_by": stage.absorbed.get(layer.id),
                    "fallback": True,
                    "match": match_dict,
                    "heading": None,
                    "carrier": None,
                    "note": "",
                }
            )
            continue
        element = element_by_id[match.element_id]
        rule = str(res.entry.get("colour_rule", "keep_hue"))
        answer = element.get("answer_bearing") is True
        notes: list[str] = []
        descriptor = res.descriptor
        base = res.base_archetype
        # footprint (SPEC 4.2 blocked_footprint; fragments are detail, never refused)
        fp_entry = rr.footprint_for(descriptor, camera_mode, layer.shape_class)
        if (
            not layer.fragment
            and layer.id not in detail
            and layer.id not in stage.absorbed
            and not res.structure
        ):
            if fp_entry is None:
                refusals.append(
                    Refusal(
                        "blocked_footprint",
                        "camera_not_in_footprint",
                        res.element,
                        layer.id,
                        {"camera": camera_mode, "object": res.key},
                        f"{res.key} has no {camera_mode} footprint",
                    )
                )
            else:
                iou = float(fp_entry.get("iou", 1.0))
                bar = rp.FOOTPRINT_MIN_IOU_ANSWER if answer else rp.FOOTPRINT_MIN_IOU_OTHER
                if not rr.footprint_accepts(fp_entry, layer.shape_class):
                    refusals.append(
                        Refusal(
                            "blocked_footprint",
                            "shape_class",
                            res.element,
                            layer.id,
                            {
                                "layer_shape": layer.shape_class,
                                "object_class": fp_entry.get("class"),
                                "object": res.key,
                            },
                            f"{res.key} reads as {fp_entry.get('class')} from {camera_mode}, "
                            f"the layer is a {layer.shape_class}",
                        )
                    )
                elif iou < bar:
                    refusals.append(
                        Refusal(
                            "blocked_footprint",
                            "iou",
                            res.element,
                            layer.id,
                            {"iou": iou, "bar": bar, "answer_bearing": answer, "object": res.key},
                            f"{res.key} silhouette iou {iou:.2f} below {bar:.2f}",
                        )
                    )
        allowed = cp.ARCHETYPE_SHAPES.get(base, cp.ANY_SHAPE)
        if (
            allowed is not None
            and layer.shape_class not in allowed
            and (layer.fragment or res.descriptor.get("synthesised") == "v1_archetype")
        ):
            notes.append(f"{base} cannot take a {layer.shape_class}; extruded_slab")
            downgrades.setdefault(f"{base} <- {layer.shape_class}", []).append(layer.id)
            base = "extruded_slab"
        # colour (SPEC 2.1 colour block; vocabulary 7.3 check 4)
        target, lift_note = colour_target(layer, rule, res.kind)
        if lift_note:
            notes.append(lift_note)
        colour = descriptor.get("colour") or {}
        if rule in ("keep_hue", "keep_exact") and answer and not layer.fragment:
            visible = (colour.get("visible_fraction") or {}).get(camera_mode)
            problems: list[tuple[str, dict[str, Any]]] = []
            if colour.get("colourable") is False:
                problems.append(("not_colourable", {"object": res.key}))
            if isinstance(visible, (int, float)) and float(visible) < 0.6:
                problems.append(("visible_fraction", {"visible_fraction": float(visible)}))
            if (
                colour.get("finish") == "gloss"
                and float(colour.get("highlight_fraction", 0.0)) > 0.10
            ):
                problems.append(
                    ("gloss_highlight", {"highlight_fraction": colour.get("highlight_fraction")})
                )
            ok, why = hue_allowed(descriptor, target)
            if not ok:
                problems.append(("hue_not_allowed", {"target_rgb": target, "why": why}))
            for rule_name, numbers in problems:
                refusals.append(
                    Refusal(
                        "blocked_contrast",
                        rule_name,
                        res.element,
                        layer.id,
                        {**numbers, "colour_rule": rule},
                        f"{res.key} cannot carry {rule} {target}: {rule_name}",
                    )
                )
        if rule == "free":
            default_rgb = colour.get("default_rgb")
            base_rgb = (
                [int(round(c)) for c in default_rgb]
                if isinstance(default_rgb, (list, tuple)) and len(default_rgb) == 3
                else list(target)
            )
        else:
            base_rgb = list(target)
        used_rule, height_world = height_world_for(res, fp)
        if res.kind == "structure" or base in cp.CANYON_ARCHETYPES:
            if (
                base in cp.CANYON_ARCHETYPES
                and layer.area_px > cp.CANYON_AREA_FRACTION * stage.frame_area
                and height_world > cp.CANYON_MAX_HEIGHT_FACTOR * fp
            ):
                height_world = cp.r4(cp.CANYON_MAX_HEIGHT_FACTOR * fp)
                notes.append("structure height capped (canyon)")
        size_actual = layer.footprint_px * scale.metres_per_px
        if res.kind in rr.SIZED_KINDS and not layer.fragment:
            bound_sizes.setdefault(layer.id, []).append(size_actual)
        heading_rule = str(descriptor.get("heading") or "none")
        bindings.append(
            {
                "layer": layer.id,
                "kind": layer.kind,
                "element": res.element,
                "role": element.get("role"),
                "answer_bearing": answer,
                "shape_class": layer.shape_class,
                "archetype": res.archetype,
                "base_archetype": base,
                "object": res.key,
                "object_kind": res.kind,
                "kit": res.kit,
                "description": str(res.entry.get("notes") or descriptor.get("name") or res.key),
                "pbr": None,
                "base_rgb": base_rgb,
                "tint_linear": None,
                "expected_rgb": list(base_rgb),
                "colour_rule": rule,
                "roughness": cp.r3(rr.roughness_for(descriptor)),
                "tile_world": None,
                "uv_scale": None,
                "height_rule": used_rule,
                "height_world": height_world,
                "footprint_world": cp.r4(fp),
                "size_m": cp.r4(size_actual) if res.kind in rr.SIZED_KINDS else None,
                "pass_index": stage.pass_index[layer.id],
                "build": True,
                "absorbed_by": None,
                "fallback": False,
                "match": match.to_dict(),
                "heading": {
                    "rule": heading_rule,
                    "pose_deg": res.entry.get("pose_deg"),
                    "symmetry": descriptor.get("symmetry", 0),
                    "max_turn_deg": None,
                },
                "carrier": None,
                "structure_binding": res.key if res.structure else None,
                "descriptor_sha256": registries.object_sha(res.kit or res.key),
                "note": "; ".join(notes),
            }
        )
    for pair, ids in sorted(downgrades.items()):
        preview = ", ".join(ids[:4]) + (" ..." if len(ids) > 4 else "")
        warnings.append(f"{len(ids)} layers downgraded to extruded_slab ({pair}): {preview}")
    binding_by_layer = {b["layer"]: b for b in bindings}

    # --- 4. scale checks (SPEC 4.2 blocked_scale) -----------------------------------------------
    checked_objects: set[str] = set()
    for layer in layers:
        res = resolved.get(layer.id)
        if res is None or layer.fragment or layer.id in detail or layer.id in stage.absorbed:
            continue
        if res.kind not in rr.SIZED_KINDS:
            continue
        object_frame = res.descriptor.get("frame_m")
        if res.key not in checked_objects:
            checked_objects.add(res.key)
            allowed = rp.range_intersection(object_frame, env_frame)
            if object_frame is not None and env_frame is not None:
                inside = allowed is not None and allowed[0] <= scale.frame_m <= allowed[1]
                if not inside:
                    refusals.append(
                        Refusal(
                            "blocked_scale",
                            "frame_m",
                            res.element,
                            layer.id,
                            {
                                **scale.to_dict(),
                                "object": res.key,
                                "object_frame_m": object_frame,
                                "environment_frame_m": env_frame,
                                "allowed": list(allowed) if allowed else None,
                            },
                            f"frame {scale.frame_m:.2f} m outside {res.key} "
                            f"{object_frame} ∩ {environment.get('id')} {env_frame}",
                        )
                    )
        size_m = res.descriptor.get("size_m") or {}
        lo, hi = size_m.get("min"), size_m.get("max")
        actual = layer.footprint_px * scale.metres_per_px
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
            inside = float(lo) - 1e-9 <= actual <= float(hi) + 1e-9
            values = size_m.get("values")
            if inside and size_m.get("variability") == "discrete" and isinstance(values, list):
                inside = any(abs(actual - float(v)) <= 0.10 * float(v) for v in values if v)
            if not inside:
                refusals.append(
                    Refusal(
                        "blocked_scale",
                        "size_spread",
                        res.element,
                        layer.id,
                        {
                            "size_m": cp.r4(actual),
                            "size_m_range": [lo, hi],
                            "variability": size_m.get("variability"),
                            "values": values,
                            "footprint_px": cp.r3(layer.footprint_px),
                            "metres_per_px": scale.to_dict()["metres_per_px"],
                        },
                        f"{res.key} would be {actual:.3f} m; its size is {lo}-{hi} m",
                    )
                )

    # --- 5. dynamics (SPEC 4.2 blocked_dynamics) ----------------------------------------------
    # Bodies the overlap rule tests: opaque objects with a filled outline. Structures (the
    # environment's rails at the layer's footprint), marks and lights are penetrable; a line-class
    # layer's box says nothing about its ink. In a side view two solids may overlap in the image
    # -- one is nearer the camera, and the engine stacks them along the normal in paint order --
    # so the rule applies to top-down cameras, where the normal is up and a floor holds one body.
    bodies: dict[str, rp.Body] = {}
    for layer in layers:
        res = resolved.get(layer.id)
        if res is None or layer.fragment or layer.id in stage.absorbed:
            continue
        if res.kind in ("mark", "light", "structure") or layer.shape_class in cp.LINE_SHAPES:
            continue
        if layer.shape_class in ("text", "arrow"):
            continue
        bodies[layer.id] = rp.Body(
            layer.id, layer.shape_class, facts.get(layer.id), layer.bbox, layer.area_px
        )
    siblings_by_element: dict[str, list[rp.TrackFacts]] = {}
    for layer in layers:
        res = resolved.get(layer.id)
        if res is not None and layer.id in facts:
            siblings_by_element.setdefault(res.element, []).append(facts[layer.id])
    for layer in layers:
        res = resolved.get(layer.id)
        b = binding_by_layer.get(layer.id)
        if res is None or b is None or layer.fragment or layer.id in stage.absorbed:
            continue
        rule = b["colour_rule"]
        dyn = rr.dynamics_of(res.descriptor)
        track = facts.get(layer.id)
        siblings = siblings_by_element.get(res.element, [])

        def refuse(rule_name: str, numbers: dict[str, Any], note: str) -> None:
            refusals.append(
                Refusal("blocked_dynamics", rule_name, res.element, layer.id, numbers, note)
            )

        if track is not None and rule != "free":
            if not dyn.get("translate", True) and not layer.stationary and track.rigid:
                refuse(
                    "translate",
                    {
                        "kind": res.kind,
                        "object": res.key,
                        "median_speed_px": cp.r3(track.median_speed_px),
                    },
                    f"{res.key} ({res.kind}) cannot translate; the track moves",
                )
            scaled, numbers = rp.shows_scale(track)
            if not dyn.get("scale", False) and scaled:
                refuse(
                    "scale",
                    {**numbers, "object": res.key},
                    f"{res.key} cannot scale; the state does",
                )
            recoloured = bool(track.recolour_frames) or any(
                pr.rgb_distance(c, track.rgbs[0]) > 20.0 for c in track.rgbs[1:]
            )
            if not dyn.get("recolour", False) and recoloured:
                refuse(
                    "recolour",
                    {
                        "recolour_frames": track.recolour_frames,
                        "colours": track.rgbs,
                        "object": res.key,
                    },
                    f"{res.key} cannot recolour; the state does",
                )
            appear = str(dyn.get("appear", "any"))
            if track.birth > 0 and appear != "any":
                edge = rp.touches_edge(track.boxes[0], width, height, layer.footprint_px)
                relay = rp.relays(track, siblings, layer.footprint_px)
                if track.split_at_birth:
                    relay = relay or "split"
                # a relayed / split track is one object the tracker renamed, whatever the rule
                if not relay and (appear == "never" or not edge):
                    refuse(
                        "appear",
                        {"birth": track.birth, "at_edge": edge, "relays": relay, "rule": appear},
                        f"{res.key} appears at frame {track.birth} away from the edge",
                    )
            vanish = str(dyn.get("vanish", "any"))
            if track.death < frames_total - 1 and vanish != "any":
                edge = rp.touches_edge(track.boxes[-1], width, height, layer.footprint_px)
                relay = rp.relayed_by(track, siblings, layer.footprint_px)
                if track.merged_at_death:
                    relay = relay or "merge"
                if not relay and (vanish == "never" or not edge):
                    refuse(
                        "vanish",
                        {
                            "death": track.death,
                            "at_edge": edge,
                            "relayed_by": relay,
                            "rule": vanish,
                        },
                        f"{res.key} vanishes at frame {track.death} away from the edge",
                    )
        if (
            str(dyn.get("overlap", "forbid")) == "forbid"
            and layer.id in bodies
            and camera_mode != "side"
        ):
            others = [
                other
                for other_id, other in bodies.items()
                if other_id != layer.id
                and str(rr.dynamics_of(resolved[other_id].descriptor).get("overlap"))
                != "penetrable"
            ]
            hits = rp.intersecting_frames(bodies[layer.id], others, frames_total)
            if hits:
                refuse(
                    "overlap",
                    {"frames": [[f, o] for f, o in hits[:8]], "hits": len(hits), "object": res.key},
                    f"{res.key} intersects {hits[0][1]} on frame {hits[0][0]}",
                )

    # --- 6. heading (SPEC 4.2 blocked_heading) ---------------------------------------------------
    for layer in layers:
        res = resolved.get(layer.id)
        b = binding_by_layer.get(layer.id)
        if res is None or b is None or layer.fragment or layer.id in stage.absorbed:
            continue
        heading = str(res.descriptor.get("heading") or "none")
        track = facts.get(layer.id)
        if heading in FRONT_HEADINGS and track is not None and not layer.stationary:
            turn = rp.max_turn_deg(rp.smoothed_headings(track))
            b["heading"]["max_turn_deg"] = cp.r3(turn)
            turns_in_place = rr.dynamics_of(res.descriptor).get("turn_in_place") is True
            if turn > rp.HEADING_MAX_TURN_DEG and not turns_in_place:
                refusals.append(
                    Refusal(
                        "blocked_heading",
                        "turn",
                        res.element,
                        layer.id,
                        {"max_turn_deg": cp.r3(turn), "bar": rp.HEADING_MAX_TURN_DEG},
                        f"{res.key} faces its velocity, which turns {turn:.0f} deg",
                    )
                )
        ratio = res.descriptor.get("height_ratio")
        if (
            camera_mode == "oblique_low"
            and b["answer_bearing"]
            and isinstance(ratio, (int, float))
            and float(ratio) > rp.OBLIQUE_MAX_HEIGHT_RATIO
        ):
            refusals.append(
                Refusal(
                    "blocked_heading",
                    "height_ratio_oblique",
                    res.element,
                    layer.id,
                    {"height_ratio": float(ratio), "bar": rp.OBLIQUE_MAX_HEIGHT_RATIO},
                    f"{res.key} is {float(ratio):.2f} tall per footprint at oblique_low",
                )
            )

    # --- 7. surface class + contrast predictor (SPEC 4.2 blocked_contrast, 4.3, D4) ---------------
    requested = str(domain.get("surface") or "auto")
    candidates = surface_candidates(environment, requested)
    if not candidates:
        raise CompileError(f"{environment.get('id')} offers no surface for {requested!r}")
    board = environment.get("board") or {}
    coverage = float((environment.get("coverage") or {}).get(camera_mode, cp.FRAME_COVERAGE))
    surround_entry = pbr_by_name.get(str(board.get("surround_pbr") or ""))
    surround_rgb = list(surround_entry["albedo_rgb"]) if surround_entry else None
    board_on = bool(board.get("enabled")) and camera_mode != "side"
    answer_bindings = [
        b
        for b in bindings
        if b["build"]
        and b["answer_bearing"]
        and b["object"] is not None
        and not layer_by_id[b["layer"]].fragment
    ]

    def evaluate(
        cls: str,
    ) -> tuple[
        cp.MaterialChoice, dict[str, Any], dict[str, Any], dict[str, rp.Separation], list[str]
    ]:
        choice, report = resolve_surface(environment, cls, pbr_by_name, m_per_unit)
        exposure = rp.exposure_stops(
            choice.expected_rgb, surround_rgb if board_on else None, coverage
        )
        seps: dict[str, rp.Separation] = {}
        failing: list[str] = []
        ground_l = pr.lightness(choice.expected_rgb)
        for b in answer_bindings:
            sep = rp.predict_separation(b["base_rgb"], choice.expected_rgb, exposure["stops"])
            seps[b["layer"]] = sep
            kind = b["object_kind"]
            if kind in BODY_KINDS and not sep.clears:
                failing.append(b["layer"])
            elif kind == "light" and (ground_l >= LIGHT_MAX_GROUND_L or not sep.clears):
                failing.append(b["layer"])
        return choice, report, exposure, seps, failing

    evaluations = [(cls, *evaluate(cls)) for cls in candidates]
    chosen = next((ev for ev in evaluations if not ev[5]), None)
    surface_fallback = None
    if chosen is None:
        chosen = min(evaluations, key=lambda ev: (len(ev[5]), candidates.index(ev[0])))
    elif chosen[0] != candidates[0] and requested != "auto":
        surface_fallback = "blocked_contrast"
    surface_class, ground_choice, surface_report, exposure, separations, failing = chosen
    if surface_fallback:
        first = evaluations[0]
        worst = [first[4][x].to_dict() for x in first[5]]
        warnings.append(
            f"surface {requested} downgraded to {surface_class}: {len(first[5])} answer "
            f"elements below the contrast bars on {requested}"
        )
        surface_report["fallback_from"] = {"surface_class": requested, "failing": worst}
    ground_l = pr.lightness(ground_choice.expected_rgb)
    ground_chroma = rp.chroma(rp.lab(ground_choice.expected_rgb))
    for layer_id in failing:
        b = binding_by_layer[layer_id]
        sep = separations[layer_id]
        rule_name = "contrast"
        if b["object_kind"] == "light" and ground_l >= LIGHT_MAX_GROUND_L:
            rule_name = "light_on_pale_ground"
        refusals.append(
            Refusal(
                "blocked_contrast",
                rule_name,
                b["element"],
                layer_id,
                {**sep.to_dict(), "surface_class": surface_class, "ground_l": cp.r3(ground_l)},
                f"{b['object']} on {environment.get('id')} {surface_class}: predicted dL* "
                f"{sep.delta_l:.1f} / dE00 {sep.de00:.1f} below 20 / 40",
            )
        )
    # ground chroma / roughness under a hue-gated answer body (SPEC 4.2 blocked_footprint). An
    # achromatic keep_hue body is gated on chroma <= 20, not hue, so a chroma-45 cloth under an
    # 8-ball is legal (SPEC 2.3 compiles O-15 on C); a chromatic or keep_exact body is not.
    hue_bodies = [
        b
        for b in answer_bindings
        if b["object_kind"] in BODY_KINDS
        and (
            b["colour_rule"] == "keep_exact"
            or (
                b["colour_rule"] == "keep_hue"
                and rp.chroma(rp.lab(layer_by_id[b["layer"]].rgb)) > ACHROMATIC_TARGET_CHROMA
            )
        )
    ]
    if hue_bodies and ground_chroma >= rp.GROUND_MAX_CHROMA_UNDER_HUE_BODY:
        refusals.append(
            Refusal(
                "blocked_footprint",
                "ground_chroma",
                hue_bodies[0]["element"],
                hue_bodies[0]["layer"],
                {
                    "ground_chroma": cp.r3(ground_chroma),
                    "bar": rp.GROUND_MAX_CHROMA_UNDER_HUE_BODY,
                    "surface_class": surface_class,
                },
                f"chroma {ground_chroma:.1f} ground under a hue-gated answer body",
            )
        )
    if hue_bodies and ground_choice.roughness < rp.GROUND_MIN_ROUGHNESS_UNDER_HUE_BODY:
        refusals.append(
            Refusal(
                "blocked_footprint",
                "ground_roughness",
                hue_bodies[0]["element"],
                hue_bodies[0]["layer"],
                {
                    "roughness": ground_choice.roughness,
                    "bar": rp.GROUND_MIN_ROUGHNESS_UNDER_HUE_BODY,
                },
                f"roughness {ground_choice.roughness} ground under a hue-gated answer body",
            )
        )
    ground_rgb = ground_choice.expected_rgb

    # --- 8. presentation, carriers (SPEC 4.3) -----------------------------------------------------
    for b in bindings:
        layer = layer_by_id[b["layer"]]
        res = resolved.get(b["layer"])
        shim = {**b, "archetype": b["base_archetype"]}
        is_mark = pr.is_answer_mark(
            shim, element_by_id.get(b["element"] or ""), layer.thickness_px, body=layer.body
        )
        b["presentation"] = None
        if is_mark:
            b["presentation"] = pr.mark_presentation(
                rgb=b["base_rgb"],
                thickness_px=layer.thickness_px,
                ground_rgb=ground_rgb,
                width=width,
                height=height,
                hint_text="light lit" if b["object_kind"] == "light" else "",
                merge_absorbed=[c for c, parent in stage.absorbed.items() if parent == b["layer"]],
            )
        elif (
            b["build"]
            and b["answer_bearing"]
            and b["base_archetype"] in pr.LINE_SOLID_ARCHETYPES
            and b["shape_class"] in pr.LINE_SOLID_SHAPES
        ):
            b["presentation"] = pr.stroke_presentation(layer.thickness_px, width, height)
        sep = separations.get(b["layer"])
        if sep is None:
            continue
        presentation = dict(b["presentation"] or {"mark": False})
        presentation["predicted_delta_l"] = round(sep.delta_l, 2)
        presentation["predicted_de00"] = round(sep.de00, 2)
        presentation["exposure_stops"] = exposure["stops"]
        presentation["v1_mark_risk"] = False
        if b["object_kind"] == "mark" and res is not None:
            declared = str((res.descriptor.get("colour") or {}).get("contrast_carrier") or "none")
            if sep.clears:
                b["carrier"] = {"kind": "none", "waived": True, "declared": declared}
                presentation["v1_mark_risk"] = bool(is_mark)
            elif declared != "none":
                b["carrier"] = {
                    **carrier_block(
                        declared, b["base_rgb"], ground_rgb, layer.thickness_px, width, height
                    ),
                    "waived": False,
                    "declared": declared,
                }
                presentation["v1_mark_risk"] = True
                presentation["halo"] = {"rgb": b["carrier"]["rgb"], "px": b["carrier"]["px"]}
            else:
                b["carrier"] = {"kind": "none", "waived": False, "declared": declared}
                presentation["v1_mark_risk"] = True
                refusals.append(
                    Refusal(
                        "blocked_carrier",
                        "carrier",
                        b["element"],
                        b["layer"],
                        {**sep.to_dict(), "contrast_carrier": declared},
                        f"{b['object']} mark predicts dL* {sep.delta_l:.1f} / dE00 {sep.de00:.1f} "
                        "below the bars with no contrast carrier",
                    )
                )
        b["presentation"] = presentation
    adjusted = cp.separate_structure_from_ground(bindings, element_by_id, ground_rgb, pbr_by_name)
    if adjusted:
        warnings.append(
            f"{len(adjusted)} structure layers re-valued off the ground: {adjusted[:6]}"
        )

    # --- 9. camera, occlusion (SPEC 4.2 blocked_occlusion) -------------------------------------
    camera_rng = cp.sub_rng(seed, "camera")
    camera: dict[str, Any] = {"mode": camera_mode, "tilt_deg": 0.0, "azimuth_deg": 0.0}
    if camera_mode == "oblique_low":
        camera["tilt_deg"] = round(camera_rng.uniform(*cp.OBLIQUE_TILT_RANGE), 2)
        camera["azimuth_deg"] = round(
            camera_rng.uniform(-cp.OBLIQUE_AZIMUTH_JITTER, cp.OBLIQUE_AZIMUTH_JITTER), 2
        )
    camera["focal_mm"] = cp.FOCAL_MM
    camera["coverage"] = cp.r3(coverage)
    solids: list[rp.SolidFootprint] = []
    for b in bindings:
        if not b["build"] or b["object_kind"] != "solid":
            continue
        layer = layer_by_id[b["layer"]]
        if layer.fragment:
            continue
        track = facts.get(layer.id)
        if track is not None:
            boxes = {f: box for f, box in zip(track.frames, track.boxes)}
        elif layer.bbox is not None:
            boxes = {f: list(layer.bbox) for f in range(frames_total)}
        else:
            continue
        height_px = float(b["height_world"]) / k_world
        solids.append(
            rp.SolidFootprint(
                layer.id,
                height_px,
                boxes,
                b["answer_bearing"],
                height_px >= rp.OCCLUSION_TALL_HEIGHT_FACTOR * layer.footprint_px,
            )
        )
    visible = rp.predict_visible(
        solids,
        width=width,
        height=height,
        coverage=coverage,
        focal_mm=cp.FOCAL_MM,
        tilt_deg=float(camera["tilt_deg"]),
        azimuth_deg=float(camera["azimuth_deg"]),
        mode=camera_mode,
    )
    for solid in solids:
        rows = visible.get(solid.layer, [])
        if not solid.answer or not solid.tall or not rows:
            continue
        hidden = sum(1 for _, v in rows if v < rp.OCCLUSION_MIN_VISIBLE)
        fraction = hidden / len(rows)
        if fraction > rp.OCCLUSION_MAX_HIDDEN_FRAME_FRACTION:
            b = binding_by_layer[solid.layer]
            refusals.append(
                Refusal(
                    "blocked_occlusion",
                    "predicted_visible",
                    b["element"],
                    solid.layer,
                    {
                        "hidden_frames": hidden,
                        "frames": len(rows),
                        "hidden_fraction": cp.r4(fraction),
                        "bar": rp.OCCLUSION_MAX_HIDDEN_FRAME_FRACTION,
                        "min_visible": min(v for _, v in rows),
                    },
                    f"{b['object']} predicted < 50 % visible on {hidden} of {len(rows)} frames",
                )
            )

    # --- 10. world, environment block, surround ---------------------------------------------
    colour_answer = any(
        b["answer_bearing"] and b["build"] and cp.hsv(b["base_rgb"])[1] >= cp.ACHROMATIC_SATURATION
        for b in bindings
    )
    hdri, hdri_report = choose_hdri_v2(
        environment, domain, list(index.get("hdri", [])), seed, colour_answer
    )
    lighting = environment.get("lighting") or {}
    sun = cp.sun_for(hdri, {"lighting": {"time": str(lighting.get("time") or "")}})
    if not lighting.get("sun", False) and sun.get("enabled"):
        sun = {"enabled": False, "reason": "registry lighting.sun is false"}
    answer_hues = [
        cp.hsv(b["base_rgb"])[0]
        for b in bindings
        if b["answer_bearing"]
        and b["build"]
        and cp.hsv(b["base_rgb"])[1] >= cp.ACHROMATIC_SATURATION
    ]
    env_rules = [r for r in environment.get("drop_rules", []) or [] if isinstance(r, dict)]
    frame_kit = apply_drop_rules(
        [i for i in environment.get("frame_kit", []) or [] if isinstance(i, dict)],
        env_rules,
        answer_hues,
    )
    props = apply_drop_rules(
        [i for i in environment.get("props", []) or [] if isinstance(i, dict)],
        env_rules,
        answer_hues,
    )
    if board_on and surround_entry is not None:
        surround: dict[str, Any] = {
            "board": True,
            "pbr": surround_entry["name"],
            "base_rgb": list(surround_entry["albedo_rgb"]),
            "tint_linear": None,
            "expected_rgb": list(surround_entry["albedo_rgb"]),
            "roughness": cp.r3(surround_entry.get("roughness_mean") or cp.DEFAULT_ROUGHNESS),
            "tile_world": surround_entry.get("tile_world"),
            "uv_scale": cp.r3(cp.WORLD_SIDE / surround_entry["tile_world"])
            if surround_entry.get("tile_world")
            else None,
            "note": f"registry board.surround_pbr {surround_entry['name']}",
        }
    elif board_on:
        flat = cp.with_lightness(
            [128, 126, 122], ground_l - 25.0 if ground_l >= 50 else ground_l + 25.0
        )
        surround = {
            "board": True,
            "pbr": None,
            "base_rgb": flat,
            "tint_linear": None,
            "expected_rgb": flat,
            "roughness": cp.DEFAULT_ROUGHNESS,
            "tile_world": None,
            "uv_scale": None,
            "note": "registry names no surround scan; flat colour",
        }
    else:
        surround = {
            "board": False,
            "note": "side view: the floor and backdrop fill the margin"
            if camera_mode == "side"
            else f"{environment.get('id')}: open ground continues",
        }
    keep_exact = any(
        b["colour_rule"] == "keep_exact" and b["answer_bearing"] and not b["fallback"]
        for b in bindings
    )
    saturated_answer = any(
        b["colour_rule"] == "keep_hue"
        and b["answer_bearing"]
        and b["build"]
        and cp.hsv(b["base_rgb"])[1] >= cp.SATURATED_ANSWER_MIN_S
        and cp.hsv(b["base_rgb"])[2] >= cp.SATURATED_ANSWER_MIN_V
        for b in bindings
    )
    view_transform = (
        "Standard" if keep_exact else ("AgX" if not saturated_answer else cp.NEUTRAL_VIEW)
    )
    built = [b for b in bindings if b["build"]]
    transmissive = any(b["base_archetype"] in cp.BUDGET_TRANSMISSIVE_ARCHETYPES for b in built)
    lamps = sum(1 for b in built if b["base_archetype"] == "emissive_light")

    # --- 11. status, report ---------------------------------------------------------------------
    plan_status = status
    statuses = {r.status for r in refusals}
    for candidate in STATUS_PRECEDENCE:
        if candidate in statuses:
            plan_status = candidate
            break
    bound_per_element: dict[str, int] = {}
    for b in bindings:
        if b["element"]:
            bound_per_element[b["element"]] = bound_per_element.get(b["element"], 0) + 1
    answer_unbound = [
        e["id"]
        for e in elements
        if e.get("answer_bearing") is True and e["id"] not in bound_per_element
    ]
    if answer_unbound:
        warnings.append("answer-bearing elements bound to no layer: " + ", ".join(answer_unbound))
    n_layers, n_bound = len(layers), len(stage.matches)
    report = {
        "layers": n_layers,
        "bound": n_bound,
        "unbound": n_layers - n_bound,
        "coverage": cp.r4(n_bound / n_layers) if n_layers else 1.0,
        "absorbed": len(stage.absorbed),
        "painted_fallback": n_layers - n_bound - len(stage.absorbed) - len(stage.fallback_solids),
        "solid_fallback": sorted(stage.fallback_solids, key=lambda x: layer_by_id[x].order),
        "coverage_with_absorbed": cp.r4((n_bound + len(stage.absorbed)) / n_layers)
        if n_layers
        else 1.0,
        "fragments_bound": sum(
            1 for layer in layers if layer.fragment and layer.id in stage.matches
        ),
        "tracks": sum(1 for layer in layers if layer.kind == "track"),
        "tracks_bound": sum(
            1 for layer in layers if layer.kind == "track" and layer.id in stage.matches
        ),
        "answer_bearing_layers": len(stage.answer_colours),
        "elements_bound": sorted(bound_per_element),
        "elements_without_layers": [e["id"] for e in elements if e["id"] not in bound_per_element],
        "answer_elements_without_layers": answer_unbound,
        "pass_index_overflow": stage.overflow,
        "objects_bound": sorted({b["object"] for b in bindings if b["object"]}),
        "refusals": len(refusals),
        "warnings": warnings,
    }
    for b in bindings:
        b["layer_kind"] = b.pop("kind")
        b["kind"] = b.pop("object_kind")
    return {
        "schema": cp.PLAN_SCHEMA,
        "family": family,
        "sample": sample,
        "domain_index": int(domain["index"]),
        "domain_key": key,
        "seed": seed,
        "status": plan_status,
        "refusals": [r.to_dict() for r in refusals],
        "state": state_ref,
        "output": {
            "width": width,
            "height": height,
            "fps": float(state["fps"]),
            "frames": frames_total,
        },
        "view": card.get("view", "top_down"),
        "camera": camera,
        "environment": {
            "id": environment.get("id"),
            "board": {**board, "enabled": board_on},
            "coverage": cp.r3(coverage),
            "m_per_unit": cp.r4(m_per_unit),
            "frame_kit": frame_kit,
            "props": props,
            "wear": list(environment.get("wear", []) or []),
            "backdrop": environment.get("backdrop"),
            "structure_bindings": environment.get("structure_bindings"),
            "lighting": lighting,
            "mechanisms": environment.get("mechanisms"),
        },
        "surface_class": surface_class,
        "surface_fallback": surface_fallback,
        "scale": scale.to_dict(),
        "exposure": exposure,
        "world": {
            "hdri": hdri["name"] if hdri else None,
            "hdri_strength": cp.r3(hdri["strength_suggested"]) if hdri else 1.0,
            "hdri_match": hdri_report,
            "sun": sun,
            "key_light": {
                "kelvin": lighting.get("key_k"),
                "elevation_min_deg": lighting.get("key_elevation_min"),
            },
            "back_light": any(b["base_archetype"] in cp.TRANSMISSIVE_ARCHETYPES for b in bindings),
        },
        "ground": {
            "pbr": ground_choice.pbr,
            "base_rgb": ground_choice.base_rgb,
            "tint_linear": ground_choice.tint_linear,
            "expected_rgb": ground_choice.expected_rgb,
            "roughness": ground_choice.roughness,
            "tile_world": ground_choice.tile_world,
            "uv_scale": cp.r3(cp.WORLD_SIDE / ground_choice.tile_world)
            if ground_choice.tile_world
            else None,
            "keep_colour": False,
            "clash": bool(failing),
            "tries": len(evaluations),
            "finish": None,
            "class_matched": True,
            "value_target_l": surface_report.get("value_target_l"),
            "look": pr.look_signature(
                {
                    "pbr": ground_choice.pbr,
                    "finish": None,
                    "expected_rgb": ground_choice.expected_rgb,
                }
            ),
            "duplicate_of": None,
            "lightness_l": cp.r3(ground_l),
            "chroma": cp.r3(ground_chroma),
            "surface": surface_report,
            "note": ground_choice.note,
        },
        "surround": surround,
        "world_cue": {
            "enabled": False,
            "kind": None,
            "reason": "v2 plan: environment.frame_kit / props replace the world cue",
        },
        "bindings": bindings,
        "occlusion": {
            "predicted_visible": visible,
            "min_visible": rp.OCCLUSION_MIN_VISIBLE,
            "max_hidden_frame_fraction": rp.OCCLUSION_MAX_HIDDEN_FRAME_FRACTION,
        },
        "dressing": {
            "enabled": False,
            "clearance": cp.DRESSING_CLEARANCE,
            "count": 0,
            "prompts": [],
            "seed": cp.sub_rng(seed, "dressing").randrange(2**31),
            "note": "v2 plan: registry props dress the margin",
        },
        "unbound": [item["layer"] for item in stage.unbound_detail],
        "unbound_detail": stage.unbound_detail,
        "render": {
            "engine": "cycles",
            "samples": cp.RENDER_SAMPLES,
            "adaptive_threshold": cp.ADAPTIVE_THRESHOLD,
            "denoise": True,
            "denoise_prefilter": "FAST",
            "bounces": dict(cp.BOUNCES_TRANSMISSIVE if transmissive else cp.BOUNCES_OPAQUE),
            "caustics": transmissive,
            "light_tree": lamps >= cp.LIGHT_TREE_MIN_LAMPS,
            "view_transform": view_transform,
        },
        "domain": {
            "world": environment.get("id"),
            "world_category": "real-v2",
            "setting": domain.get("description"),
            "structure_map": structure_map,
        },
        "binding_report": report,
        "provenance": {
            "compiler": COMPILER_VERSION,
            "card_schema": rr.CARD_SCHEMA_V2,
            "gate_version": rr.GATE_VERSION,
            **provenance,
            "environment_sha256": registries.environment_sha(str(environment.get("id"))),
        },
    }


# ============================================================================ sample


def compile_sample_v2(
    card: dict[str, Any],
    state: dict[str, Any],
    index: dict[str, Any],
    registries: rr.Registries,
    *,
    state_ref: str,
    provenance: dict[str, str] | None = None,
    prompt: str | None = None,
) -> cp.CompileResult:
    """Compile every domain of a v2 card for one sample (the v2 twin of ``compile_sample``).

    Args:
        card: Parsed v2 card (validated here; an invalid card raises).
        state: Parsed state.
        index: Parsed asset index.
        registries: Object / environment registries.
        state_ref: State path to record in each plan.
        provenance: Input hashes to record.
        prompt: The sample's prompt (``answer_colour_check``); None when unavailable.

    Returns:
        The result; per-domain refusals live in each plan's ``status`` / ``refusals``.

    Raises:
        CompileError: On an invalid card, an unknown registry key or a mismatched state.
    """
    report = rr.validate_card_v2(card, registries)
    if report.failures:
        raise CompileError(f"invalid v2 card {card.get('family')}: " + "; ".join(report.failures))
    if state.get("schema") != cp.STATE_SCHEMA:
        raise CompileError(f"state schema {state.get('schema')!r}, want {cp.STATE_SCHEMA!r}")
    if state.get("family") != card["family"]:
        raise CompileError(f"state family {state.get('family')!r} != card {card['family']!r}")
    for name in ("sample", "width", "height", "fps", "frames"):
        if name not in state:
            raise CompileError(f"state is missing {name!r}")
    status, reasons = cp.sample_status(card, state)
    layers = cp.state_layers(state)
    colour_check = cp.answer_colour_check(card, layers, prompt)
    for miss in colour_check["mismatches"]:
        reasons.append(
            f"answer mover {miss['element']} ({'/'.join(miss['family'])}"
            f"{', named in the prompt' if miss['named'] else ''}) has no track within "
            f"{cp.ANSWER_HUE_FAMILY_MAX_DEG:.0f} deg of its hint hue "
            f"(nearest {miss['nearest_deg']})"
        )
    if colour_check["blocking"] and status == "ready":
        status = "blocked_state_colour"
    result = cp.CompileResult(card["family"], str(state["sample"]), status, reasons)
    for domain in sorted(card.get("domains") or [], key=lambda d: int(d.get("index", 0))):
        plan = compile_domain_v2(
            card,
            state,
            domain,
            layers,
            index,
            registries,
            state_ref=state_ref,
            status=status,
            provenance=dict(provenance or {}),
        )
        plan["binding_report"]["answer_colour_check"] = colour_check
        result.plans[int(domain["index"])] = plan
        for refusal in plan["refusals"]:
            reasons.append(
                f"d{domain['index']} {refusal['status']} ({refusal['rule']}): {refusal['note']}"
            )
    return result


def median_or_none(values: list[float]) -> float | None:
    """Median of a list, or None when empty."""
    return statistics.median(values) if values else None


__all__ = [
    "COMPILER_VERSION",
    "STATUS_PRECEDENCE",
    "CompileError",
    "Refusal",
    "Resolved",
    "compile_domain_v2",
    "compile_sample_v2",
    "resolve_surface",
    "surface_candidates",
]
