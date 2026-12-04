#!/usr/bin/env python3
"""Compile explicit natural designs over read-only benchmark motion recovery."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "scripts" / "bench500"
if not BASE.exists():
    BASE = ROOT.parent / "vbvr-bench500-blender" / "scripts" / "bench500"
sys.path.insert(0, str(BASE))
import compile_plans as base  # noqa: E402
from prompt import generate_prompt  # noqa: E402

NATURAL = {
    "ceramic_cutout",
    "fabric_patch",
    "rubber_gasket",
    "metal_blank",
    "leather_patch",
    "soap_cutout",
    "wax_cutout",
    "glass_piece",
    "circuit_plate",
    "book",
    "wafer",
    "phone",
    "soap_bar",
    "timber_offcut",
    "camera_dolly",
    "pool_cleaner",
    "workboat",
    "road_sweeper",
}
LEGACY = {
    "wall_strip",
    "rod_rail",
    "rope_line",
    "groove",
    "decal_print",
    "decal_paint",
    "liquid_fill",
    "glass_block",
    "beam",
    "emissive_light",
    "foliage",
}


def read(path: Path):
    return json.loads(path.read_text())


def write(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def actor_name(value: str) -> str:
    if value in NATURAL:
        return "natural:" + value
    if value.startswith(("natural:", "proc:")) or value in LEGACY:
        return value
    # Catalogue keys are a closed vocabulary, validated inside Blender on the probe.
    return "proc:" + value


def validate_design(card):
    variants = card["variants"]
    if len(variants) != 5 or {v["index"] for v in variants} != set(range(5)):
        raise ValueError(f"{card['family']}: exactly five indexed variants required")
    for field in ("key", "subject_category", "environment"):
        if len({json.dumps(v[field], sort_keys=True) for v in variants}) != 5:
            raise ValueError(f"{card['family']}: five different {field} values required")
    for v in variants:
        for field, minimum in (("object_details", 3), ("props", 3), ("protected_state", 1)):
            if len(v.get(field, [])) < minimum:
                raise ValueError(f"{card['family']}/{v['index']}: insufficient {field}")
        mapping = v["element_map"]
        if len({m["element"] for m in mapping}) != len(mapping):
            raise ValueError("Duplicate element bindings in design")


def classify_unbound(layer, background):
    """Separate raster boundary debris from actual unsupported bodies, without dropping ink."""
    observations = layer.get("frames") or [layer]
    representative = max(observations, key=lambda f: f.get("area", 0))
    bbox = representative.get("bbox", [0, 0, 0, 0])
    width, height = bbox[2] - bbox[0] + 1, bbox[3] - bbox[1] + 1
    fill = representative.get("area", width * height) / max(width * height, 1)
    rgb = representative.get("rgb", layer.get("rgb", [0, 0, 0]))
    bg = background.get("rgb", [255, 255, 255]) if isinstance(background, dict) else background
    near_background = isinstance(bg, list) and max(abs(a - b) for a, b in zip(rgb, bg)) <= 24
    if min(width, height) <= 3:
        return "thin source line"
    if fill < 0.10 and near_background:
        return "sparse near-background raster boundary"
    if layer.get("shape_class") in {"line", "arrow", "text", "glyph"}:
        return "source instruction mark"
    return None


def compile_sample(state_path: Path, design_path: Path, out: Path, prompt: str = ""):
    design_card = read(design_path)
    validate_design(design_card)
    family = design_card["family"]
    state = read(state_path)
    card_path = BASE.parents[1] / "configs" / "bench500" / "families" / f"{family}.json"
    index_path = BASE.parents[1] / "configs" / "bench500" / "asset_index.json"
    card, index = read(card_path), read(index_path)
    # The old compiler supplies identity binding, native timing and annotation absorption.
    compiled = base.compile_sample(card, state, index, state_ref=str(state_path), prompt=prompt)
    source_elements = {element["id"]: element for element in card["elements"]}
    layers = {item["id"]: item for item in state.get("static_layers", []) + state.get("tracks", [])}
    renderer = {
        "G-273": "buoyancy.py",
        "O-23": "toppling.py",
        "O-24": "toppling.py",
        "O-25": "modular.py",
        "O-32": "route.py",
        "O-44": "tiles.py",
        "O-55": "polycube.py",
    }.get(family, "render.py")
    overrides = {}
    for override_name in ("unbound-overrides.json", "binding-overrides.json"):
        override_path = design_path.parent.parent / override_name
        if not override_path.exists():
            continue
        for item in read(override_path)["entries"]:
            if (item["family"], item["sample"]) != (family, state["sample"]):
                continue
            layer = layers.get(item["layer"])
            actual = hashlib.sha256(
                json.dumps(layer, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            if (
                item["source_video_sha256"] != state["source_sha256"]
                or item["layer_sha256"] != actual
            ):
                raise ValueError(
                    f"Stale binding evidence: {family}/{state['sample']}/{item['layer']}"
                )
            overrides[item["layer"]] = item
    results = []
    for design in design_card["variants"]:
        d = int(design["index"])
        plan = copy.deepcopy(compiled.plans[0])
        plan["domain_index"] = d
        plan["domain_key"] = design["key"]
        plan["seed"] = (
            int(
                hashlib.sha256(f"{family}/{state['sample']}/{design['key']}".encode()).hexdigest()[
                    :8
                ],
                16,
            )
            % 2**31
        )
        plan["natural_design"] = design
        plan["natural_renderer"] = renderer
        plan["domain"] = {
            "world": design["title"],
            "setting": design["task_fit"],
            "world_category": design["subject_category"],
        }
        plan["camera"]["coverage"] = 0.76
        # Fixed projective camera protects geometry, adjacency and relative measurements.
        plan["camera"]["tilt_deg"] = 0
        plan["camera"]["azimuth_deg"] = 0
        plan["dressing"] = {"enabled": False}
        plan["world_cue"] = {}
        plan["surround"] = {}
        plan["render"].update(
            samples=48,
            adaptive_threshold=0.035,
            denoise=True,
            auto_exposure=True,
            camera_response=False,
            wear=False,
            micro_bevel=False,
        )
        mapping = {m["element"]: m for m in design["element_map"]}
        warnings, refusals = [], []
        actors = {}
        for b in plan["bindings"]:
            if not b.get("build", True):
                continue
            recovered_element = layers.get(b["layer"], {}).get("natural_element")
            if recovered_element:
                if recovered_element not in mapping:
                    raise ValueError(f"Unknown recovered element: {recovered_element}")
                b["element"] = recovered_element
            reviewed = overrides.get(b["layer"])
            if reviewed and reviewed["action"] == "bind_element":
                b["element"] = reviewed["element"]
                b["natural_binding_evidence"] = reviewed
            chosen = mapping.get(b.get("element"))
            if reviewed and reviewed["action"] == "preserve_ink":
                b["archetype"] = "decal_paint"
                b["natural_binding_evidence"] = reviewed
                b["description"] = reviewed["reason"]
                warnings.append(f"Reviewed source mark {b['layer']}: {reviewed['classification']}")
                continue
            if chosen is None:
                # Marks left by codec edges remain ink. Unidentified moving bodies are not
                # silently naturalized into an arbitrary actor.
                classification = classify_unbound(
                    layers.get(b["layer"], {}), state.get("background")
                )
                if (
                    b["layer"] in plan["binding_report"].get("solid_fallback", [])
                    and not classification
                ):
                    refusals.append(f"Unidentified solid layer {b['layer']}")
                b["archetype"] = "decal_paint"
                b["description"] = "Preserved source annotation/edge; unbound to a task actor"
                warnings.append(
                    f"Unbound source mark {b['layer']}: {classification or 'preserved ink'}"
                )
                continue
            actor = chosen["actor"]
            # Give otherwise shared catalogue primitives their actual scene construction.
            # Only known round actors are specialized; shape-bearing cutout blanks retain
            # their measured polygon profiles.
            category_round = {
                "round pot-spacing carriers": "pot_carrier",
                "robot vacuum cleaners": "detailed_vacuum",
                "magnetic tabletop game pieces": "magnetic_piece",
                "wooden service tokens": "service_token",
                "electrical terminal posts": "terminal_post",
                "archive-map pins": "map_pin",
                "fluid manifold ports": "fluid_port",
                "audio patch sockets": "patch_socket",
                "electronic control-panel modules": "signal_lamp",
                "audio-console signal lamps": "signal_lamp",
                "horticultural controller indicators": "signal_lamp",
                "loading-bay signal lamps": "signal_lamp",
                "instrument status lights": "signal_lamp",
            }
            if actor in {"proc:robot_vacuum", "proc:push_pin", "proc:wooden_disc"}:
                round_kind = category_round.get(design["subject_category"])
                if round_kind:
                    actor = "natural:" + round_kind
            if family == "O-54" and "knob" in (b.get("element") or ""):
                actor = "natural:control_knob"
            if (
                chosen.get("role") == "light"
                and actor == "proc:led_dot"
                and layers.get(b["layer"], {}).get("shape_class") in {"disc", "circle"}
            ):
                actor = "natural:signal_lamp"
            recovered_role = layers.get(b["layer"], {}).get("natural_role")
            source_role = source_elements.get(b.get("element"), {}).get("role")
            is_annotation = source_role in {"annotation_answer", "annotation_info", "text_label"}
            if chosen.get("role") == "mark" or recovered_role == "mark" or is_annotation:
                actor = "decal_paint"
            if actor == "decal_print":
                # Shared task carrier or work surface supports every mark consistently.
                # Per-glyph backing cards can become unintended task-bearing cues.
                actor = "decal_paint"
            if actor == "environment_ground":
                b["build"] = False
                b["absorbed_by"] = "natural_environment"
                continue
            if actor == "polycube":
                b["build"] = False
                b["absorbed_by"] = "reconstructed_rigid_polycube"
                continue
            b["archetype"] = actor_name(actor)
            actors[b["archetype"]] = actors.get(b["archetype"], 0) + 1
            b["requested_archetype"] = b["archetype"]
            b["fallback"] = None
            b["height_world"] = None
            b["pbr"] = None
            b["tint_linear"] = None
            b["roughness"] = None
            b["description"] = "; ".join(chosen.get("details", design["object_details"]))
            b["natural_role"] = recovered_role or chosen["role"]
            b["natural_actor"] = actor
            # Preserve measured identity colour. The detailed builders set construction
            # materials separately on edges/hardware.
            b["colour_rule"] = "keep_exact" if b.get("colour_rule") == "keep_exact" else "keep_hue"
        required_actors = {
            **design.get("required_actor_counts", {}),
            **state.get("natural_required_actor_counts", {}),
        }
        for element, expected_count in required_actors.items():
            actual_count = sum(
                b.get("build", True)
                and b.get("element") == element
                and b.get("natural_role") == "solid"
                and b.get("archetype") not in {"decal_paint", "decal_print"}
                for b in plan["bindings"]
            )
            if actual_count != expected_count:
                refusals.append(
                    f"Required solid actor {element}: expected {expected_count}, got {actual_count}"
                )
        plan.update(
            generate_prompt(
                prompt, design, family=family, sample=state["sample"], bindings=plan["bindings"]
            )
        )
        strict = state.get("roundtrip", {}).get("pass") is True
        if not strict:
            refusals.append("Source recovery failed strict roundtrip; repair required")
        if compiled.status != "ready":
            refusals.extend(compiled.reasons or [compiled.status])
        plan["natural_audit"] = {
            "source_roundtrip": state.get("roundtrip"),
            "source_strict_pass": strict,
            "actors": actors,
            "warnings": warnings,
            "refusals": sorted(set(refusals)),
            "semantic_review": "pending",
            "visual_review": "pending",
            "design_sha256": sha(design_path),
            "state_sha256": sha(state_path),
        }
        plan["status"] = "blocked_natural_recovery" if refusals else "ready"
        plan["provenance"].update(natural_compiler="natural-2500/1", design_sha256=sha(design_path))
        dest = out / f"{d}.json"
        write(dest, plan)
        results.append(
            {
                "index": d,
                "plan": str(dest),
                "status": plan["status"],
                "refusals": plan["natural_audit"]["refusals"],
            }
        )
    write(out / "compile.json", {"family": family, "sample": state["sample"], "variants": results})
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--design", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--prompt", default="")
    args = p.parse_args()
    print(json.dumps(compile_sample(args.state, args.design, args.out, args.prompt), indent=2))


if __name__ == "__main__":
    main()
