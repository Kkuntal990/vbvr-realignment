#!/usr/bin/env python3
"""Natural scene descriptions with a byte-preserved benchmark instruction.

This module intentionally accepts no recovered state or answer. Family task_fit,
dynamic descriptions, element prose and trajectories are not prompt inputs: those
often describe the solution. Actor names are read after compiler overrides.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ENVIRONMENTS = {
    "air_hockey": "an air-hockey table in a recreation room",
    "bearing_inspection": "a precision-parts inspection bench",
    "beach_sports": "a firm beach-sports court with sand beyond its playing surface",
    "billiards_room": "a billiards table in a quiet games room",
    "bookshop": "a bookshop's sorting and repair counter",
    "bowling_lane": "a polished bowling lane",
    "canal_basin": "a sheltered canal service basin",
    "ceramic_workshop": "a ceramicist's glazing and finishing bench",
    "coin_service": "a coin-service technician's workbench",
    "confectionery": "a confectioner's packing counter",
    "dye_lab": "a textile-dye laboratory workbench",
    "electronics": "an electronics assembly and inspection bench",
    "film_studio": "a film-studio equipment floor",
    "greenhouse": "a greenhouse potting and spacing bench",
    "instrument_repair": "a musical-instrument repair bench",
    "mosaic_restoration": "a mosaic conservator's restoration table",
    "museum_archive": "a museum's conservation and packing table",
    "optics_lab": "an optics laboratory bench",
    "orchard_packing": "an orchard packing table",
    "park_path": "a maintained park service path",
    "pastry": "a pastry chef's preparation counter",
    "printmaking": "a printmaker's layout and proofing table",
    "recording_studio": "a recording studio's equipment workbench",
    "renovation_floor": "a carpenter's renovation work area",
    "residential_pool": "a residential swimming pool and its service area",
    "soap_packing": "an artisan soapmaker's cutting and packing counter",
    "sports_equipment": "a sports-equipment preparation bench",
    "stained_glass": "a stained-glass maker's assembly table",
    "tailoring": "a tailor's cutting and pattern-layout table",
    "theatre": "a theatre's backstage work area",
    "warehouse_aisle": "a warehouse packing and assembly aisle",
    "gasket_inspection": "a gasket inspection and packing bench",
    "garden_path": "a garden maintenance path",
    "outdoor_yard": "an outdoor equipment service yard",
}

# Singular nouns describe physical actors without inferring an answer or a count.
NOUNS = {
    "ceramic_cutout": "glazed ceramic piece",
    "fabric_patch": "woven fabric piece",
    "rubber_gasket": "rubber gasket",
    "metal_blank": "stamped metal component",
    "leather_patch": "cut leather piece",
    "soap_cutout": "moulded soap piece",
    "wax_cutout": "casting-wax piece",
    "glass_piece": "foiled glass piece",
    "circuit_plate": "circuit-board component",
    "wooden_block_kit": "wooden joinery piece",
    "foam_cutout_kit": "conservation-foam piece",
    "foam_cutout": "conservation-foam piece",
    "cookie_kit": "biscuit",
    "cookie_round": "round biscuit",
    "label_card": "printed card",
    "book": "closed hardback book",
    "wafer": "chocolate-coated wafer finger",
    "phone": "handset",
    "soap_bar": "soap bar",
    "timber_offcut": "timber offcut",
    "camera_dolly": "camera dolly",
    "pool_cleaner": "pool-cleaning robot",
    "road_sweeper": "road-sweeping vehicle",
    "workboat": "service boat",
    "toy_car": "toy car",
    "robot_vacuum": "robot vacuum cleaner",
    "billiard_ball": "billiard ball",
    "plain_ball": "ball",
    "bowling_ball": "bowling ball",
    "hockey_puck": "hockey puck",
    "wooden_disc": "wooden game piece",
    "wood_block": "wooden block",
    "push_pin": "pin",
    "o_ring": "rubber O-ring",
    "hoop": "hoop",
    "donut": "doughnut",
    "lego_brick": "interlocking construction brick",
    "stage_crate": "stage crate",
    "polycube": "joined cubic module",
    "liquid_fill": "coloured liquid",
    "glass_block": "glass component",
    "emissive_light": "indicator light",
    "led_dot": "indicator light",
    "led_line": "illuminated line",
    "light_pool": "pool of light",
    "wall_strip": "physical boundary",
    "rod_rail": "guide rail",
    "rope_line": "cord",
    "beam": "beam",
    "decal_print": "printed task mark",
    "decal_paint": "painted task mark",
    "marker_trail": "task marking",
    "chalk_trail": "chalk marking",
    "iced_biscuit": "iced biscuit",
    "pot_carrier": "pot-spacing carrier",
    "detailed_vacuum": "robot vacuum cleaner",
    "magnetic_piece": "magnetic game piece",
    "service_token": "wooden service token",
    "terminal_post": "electrical terminal post",
    "map_pin": "archive-map pin",
    "fluid_port": "fluid manifold port",
    "patch_socket": "audio patch socket",
    "signal_lamp": "signal lamp",
    "control_knob": "sliding control knob",
}

FINISHES = {
    "ceramic_cutout": "glazed faces, ceramic thickness and an unglazed edge",
    "fabric_patch": "woven faces, thin backing and stitched cut edges",
    "rubber_gasket": "matte rubber faces and a contained moulded edge",
    "metal_blank": "brushed metal faces and deburred edges",
    "leather_patch": "textured leather faces and stitched edges",
    "soap_cutout": "satin soap faces, a shallow moulded motif and cut sidewalls",
    "soap_bar": "satin soap faces, a shallow moulded motif and cut sidewalls",
    "wax_cutout": "waxy faces and solid cut edges",
    "glass_piece": "glass thickness, translucent faces and a narrow contained foil edge",
    "circuit_plate": "coloured soldermask, copper details and fibreglass edges",
    "timber_offcut": "wood grain, solid timber thickness and cut ends",
    "book": "hard covers, spines and visible page-block edges",
    "wafer": "layered wafer edges and a chocolate-coated face",
    "foam_cutout": "porous foam faces and cut sidewalls",
    "foam_cutout_kit": "porous foam faces and cut sidewalls",
    "control_knob": "a shaped grip, raised knob body and contained mounting hardware",
}
MODULE_MATERIALS = {
    "wooden_block_kit": "wooden",
    "ceramic_cutout": "glazed ceramic",
    "metal_blank": "metal",
    "wax_cutout": "casting-wax",
    "glass_piece": "glass",
}

CARRIERS = {
    "label_card": "a bound paper task sheet",
    "ceramic_cutout": "a glazed ceramic task panel",
    "fabric_patch": "a hemmed textile task panel",
    "leather_patch": "a stitched leather task panel",
    "circuit_plate": "a circuit-board task panel",
    "metal_blank": "an engraved metal task plate",
    "glass_piece": "an etched glass task panel",
    "wooden_block_kit": "a wooden task board",
    "foam_cutout_kit": "a foam-backed task panel",
    "sign_blank_kit": "a finished sign panel",
}

SHAPE_WORDS = re.compile(
    r"\b(?:shapes?|circles?|circular|discs?|disks?|triangles?|triangular|squares?|"
    r"rectangles?|rectangular|polygons?|trapezoids?|hexagons?|pentagons?|ellipses?|ovals?)\b",
    re.IGNORECASE,
)
ENTITY_WORDS = re.compile(
    r"\b(?:agents?|balls?|spheres?|bricks?|domino(?:s|es)?|blocks?|cubes?|sculptures?|"
    r"tokens?|pieces?|objects?|lights?|nodes?)\b",
    re.IGNORECASE,
)
BACKGROUND = re.compile(
    r"\b(?:white|black|plain|blank|uniform|solid.colou?red)\s+background\b", re.IGNORECASE
)


def actor_key(value):
    return value.removeprefix("natural:").removeprefix("proc:")


def joined(words):
    if len(words) < 2:
        return "".join(words)
    if len(words) == 2:
        return " and ".join(words)
    return ", ".join(words[:-1]) + ", and " + words[-1]


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def generate_prompt(
    source_prompt,
    design,
    *,
    family,
    sample,
    bindings=(),
    environment_phrase=None,
    include_finishes=True,
):
    """Return prompt fields to merge into a compiled plan after actor overrides.

    The source instruction is an exact suffix. Per-sample bindings select the
    rendered actors, but no positions, colours, counts or states are inspected.
    Catalog-only calls are explicitly marked as requiring compiler binding.
    """
    if not isinstance(source_prompt, str) or not source_prompt.strip():
        raise ValueError("A nonempty original benchmark prompt is required")
    environment = design["environment"]
    if isinstance(environment, dict):
        environment = environment["id"]
    if environment_phrase is None and environment not in ENVIRONMENTS:
        raise ValueError(f"Missing reviewed natural environment phrase: {environment}")
    scene_phrase = environment_phrase or ENVIRONMENTS[environment]
    if not isinstance(scene_phrase, str) or not scene_phrase.strip() or "\n" in scene_phrase:
        raise ValueError("Environment description must be a nonempty single-line phrase")
    subject = design["subject_category"].strip()
    if not subject or "\n" in subject:
        raise ValueError("subject_category must be a short noun phrase")
    bound = {}
    for binding in bindings:
        if binding.get("element"):
            bound.setdefault(binding["element"], set()).add(
                actor_key(binding.get("natural_actor") or binding["archetype"])
            )
    entity_legend = []
    for mapping in design["element_map"]:
        if mapping["actor"] == "environment_ground":
            continue
        if bindings and mapping["element"] not in bound:
            continue
        actors = bound.get(mapping["element"], {actor_key(mapping["actor"])})
        if mapping["actor"] == "polycube":
            # This is a special renderer's single coherent sculpture, not a
            # collection of the generic compiler's face layers.
            actors = {"polycube"}
        for actor in sorted(actors):
            entity_legend.append(
                {
                    "element": mapping["element"],
                    "actor": actor,
                    "role": mapping["role"],
                    "natural_noun": NOUNS.get(actor),
                    "material_actor": mapping.get("material_actor"),
                }
            )
    physical = [e for e in entity_legend if e["role"] in {"solid", "fluid", "light"}]
    carrier = design.get("task_carrier")
    paragraphs = [f"The scene is set at {scene_phrase}."]
    if family == "O-55":
        materials = {MODULE_MATERIALS.get(e["material_actor"], "manufactured") for e in physical}
        material = next(iter(materials)) if len(materials) == 1 else "manufactured"
        paragraphs.append(
            f"The task sculpture is a rigid assembly of joined {material} cubic modules."
        )
    elif carrier:
        key = actor_key(carrier["actor"])
        if key not in CARRIERS:
            raise ValueError(f"Missing reviewed carrier phrase: {key}")
        paragraphs.append(
            f"The task is presented on {CARRIERS[key]}; "
            "its diagram, symbols and labels remain legible."
        )
    elif physical:
        paragraphs.append(f"The task objects are {subject}.")
    else:
        paragraphs.append(
            f"The task's marks and components are presented in the setting of {subject}."
        )
    finishes = list(dict.fromkeys(FINISHES[e["actor"]] for e in physical if e["actor"] in FINISHES))
    if include_finishes and len(finishes) == 1 and not carrier and family != "O-55":
        paragraphs.append(f"Visible construction details include {finishes[0]}.")
    props = [p if isinstance(p, str) else p.get("id", p.get("key")) for p in design["props"]]
    if any(not isinstance(p, str) for p in props):
        raise ValueError("Context props require explicit semantic names")
    prop_names = [p.replace("_", " ") for p in props]
    if prop_names:
        paragraphs.append(
            f"Nearby {joined(prop_names)} provide context outside the task area. "
            "The instruction concerns the task area and its entities."
        )
    else:
        paragraphs.append("The instruction concerns the task area and its entities.")
    legend = []
    shape_terms = list(
        dict.fromkeys(m.group(0).lower() for m in SHAPE_WORDS.finditer(source_prompt))
    )
    entity_terms = list(
        dict.fromkeys(m.group(0).lower() for m in ENTITY_WORDS.finditer(source_prompt))
    )
    if shape_terms and physical:
        legend.append(
            "Shape names retain their original geometric meaning, whether they describe "
            "an object's profile or a marked region."
        )
    if family == "O-55":
        legend.append(
            "Blocks and cubes are the joined modules; the sculpture is their complete assembly."
        )
    elif entity_terms and physical:
        quoted = joined([f"“{term}”" for term in entity_terms])
        legend.append(f"The instruction's entity terms {quoted} refer to the scene's {subject}.")
    # Use the actual final actor for a uniquely mapped agent; no inferred colour,
    # role assignment, route, destination or count enters this description.
    agents = {e["natural_noun"] for e in physical if "agent" in e["element"] and e["natural_noun"]}
    if bindings and len(agents) == 1 and re.search(r"\bagent\b", source_prompt, re.IGNORECASE):
        legend.append(f"Here, “agent” denotes the {next(iter(agents))}.")
    if carrier or any(e["role"] == "mark" for e in entity_legend):
        legend.append(
            "Diagram regions, lines, arrows, labels and requested highlights "
            "keep their stated meanings."
        )
    background_references = [m.group(0) for m in BACKGROUND.finditer(source_prompt)]
    if background_references:
        legend.append(
            "A reference to a plain background denotes the natural task surface in this scene; "
            "colour names for task objects, cells, symbols and light states "
            "retain their original meaning."
        )
    if legend:
        paragraphs.append("Entity legend: " + " ".join(legend))
    prefix = "\n\n".join(paragraphs) + "\n\nTask instruction (verbatim):\n"
    natural_prompt = prefix + source_prompt
    audit = {
        "schema": "natural-prompt/v1",
        "family": family,
        "sample": sample,
        "variant": design["index"],
        "status": "instruction_preserved" if bindings else "catalog_precompile",
        "source_instruction_sha256": digest(source_prompt),
        "natural_prompt_sha256": digest(natural_prompt),
        "source_instruction_offset": len(prefix),
        "source_instruction_verbatim": natural_prompt[len(prefix) :] == source_prompt,
        "query_rewrite": "none",
        "source_terms_in_legend": shape_terms + entity_terms,
        "background_presentation_override": background_references,
        "entity_mapping_scope": "compiled_sample_bindings"
        if bindings
        else "family_design_before_binding",
        "unlabelled_actors": sorted({e["actor"] for e in entity_legend if not e["natural_noun"]}),
        "answer_state_accessed": False,
        "excluded_inputs": [
            "task_fit",
            "protected_state",
            "physical_limits",
            "element_details",
            "source_card_prose",
            "dynamics",
            "positions",
            "counts",
            "trajectories",
            "final_state",
            "benchmark_answer",
        ],
        "semantic_review": "pending",
    }
    return {
        "source_prompt": source_prompt,
        "natural_prompt": natural_prompt,
        "entity_legend": entity_legend,
        "natural_prompt_audit": audit,
    }


def _canonical_hash(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def _plain_environment(value):
    """Humanize a renderer's explicit environment name, without a closed whitelist."""
    if not isinstance(value, str) or not value.strip() or "\n" in value or len(value) > 200:
        raise ValueError("Renderer environment must be a short plain phrase")
    if value in ENVIRONMENTS:
        return ENVIRONMENTS[value]
    phrase = value.replace("_", " ").strip().rstrip(".")
    if phrase.lower().startswith(("a ", "an ", "the ")):
        return phrase
    return ("an " if phrase[0].lower() in "aeiou" else "a ") + phrase


def rendered_prompt(plan, render_report):
    """Regenerate prose from reported scene dressing, leaving both inputs unchanged.

    Only environment names, prop IDs, carrier type and actor bindings affect the
    description. The full plan/report are hashed for provenance but trajectories,
    physics outcomes, coordinates and answer annotations are never interpreted.
    A renderer without prop provenance contributes no guessed context props.
    """
    source_prompt = plan.get("source_prompt")
    if not isinstance(source_prompt, str) or not source_prompt.strip():
        raise ValueError(
            "Post-render prompts require source_prompt; backfill from source inventory"
        )
    family = plan["family"]
    sample = str(plan["sample"])
    if render_report.get("family") not in {None, family}:
        raise ValueError("Render report family does not match plan")
    if str(render_report.get("sample", sample)) != sample:
        raise ValueError("Render report sample does not match plan")
    design = copy.deepcopy(plan["natural_design"])
    presentation, origin = None, None
    for key in ("environment", "dressing"):
        item = render_report.get(key)
        if isinstance(item, dict) and ("environment" in item or "props" in item):
            presentation, origin = item, key
            break
    actual_props = []
    if presentation is not None and isinstance(presentation.get("props"), list):
        for prop in presentation["props"]:
            name = prop if isinstance(prop, str) else prop.get("id", prop.get("key"))
            if not isinstance(name, str) or not name.strip() or "\n" in name:
                raise ValueError("Rendered prop must have a plain semantic name")
            if name not in actual_props:
                actual_props.append(name)
        props_basis = f"render_report.{origin}.props"
    else:
        props_basis = "omitted: renderer supplies no actual prop list"
    planned_props = design.get("props", [])
    design["props"] = actual_props
    if presentation is not None and presentation.get("environment"):
        environment = presentation["environment"]
        if isinstance(environment, dict):
            environment = environment.get("name", environment.get("id"))
        phrase = _plain_environment(environment)
        environment_basis = f"render_report.{origin}.environment"
    elif isinstance(render_report.get("environment"), str):
        environment = render_report["environment"]
        phrase = _plain_environment(environment)
        environment_basis = "render_report.environment"
    elif family == "O-32":
        # Reviewed static renderer dispatch: route.py selects R1..R4 from
        # render_v2.route_scene, or its explicit greenhouse() for index 4.
        # No path_data, motion_validation or source pose is inspected here.
        route_scenes = {
            0: "a film studio's camera-dolly floor",
            1: "a residential swimming pool",
            2: "an urban street model with a curved asphalt lane",
            3: "a sheltered canal service basin",
            4: "a greenhouse's concrete service aisle",
        }
        environment = design["environment"]
        phrase = route_scenes[int(design["index"])]
        environment_basis = "reviewed route.py/render_v2.py static variant dispatch; props omitted"
    else:
        environment = design["environment"]
        phrase = _plain_environment(environment)
        environment_basis = "plan environment; renderer supplies no environment name"
    design["environment"] = environment
    carrier = render_report.get("task_carrier")
    if carrier is None and presentation is not None:
        carrier = presentation.get("task_carrier")
    if isinstance(carrier, dict) and carrier.get("actor"):
        design["task_carrier"] = {"actor": carrier["actor"]}
        carrier_basis = "rendered carrier record"
    else:
        design.pop("task_carrier", None)
        carrier_basis = "omitted: renderer supplies no carrier construction record"
    actual_bindings = render_report.get("bindings")
    bindings = actual_bindings if isinstance(actual_bindings, list) else plan.get("bindings", [])
    result = generate_prompt(
        source_prompt,
        design,
        family=family,
        sample=sample,
        bindings=bindings,
        environment_phrase=phrase,
        include_finishes=isinstance(actual_bindings, list),
    )
    allowed_presentation = {
        "environment": environment,
        "environment_phrase": phrase,
        "props": actual_props,
        "carrier_actor": carrier.get("actor") if isinstance(carrier, dict) else None,
        "entity_legend": result["entity_legend"],
    }
    result["natural_prompt_audit"].update(
        stage="post_render",
        status="rendered_presentation_instruction_preserved",
        environment_basis=environment_basis,
        props_basis=props_basis,
        carrier_basis=carrier_basis,
        bindings_basis="render_report.bindings"
        if isinstance(actual_bindings, list)
        else "plan.bindings",
        actual_props=actual_props,
        omitted_planned_props=[p for p in planned_props if p not in actual_props],
        added_reported_props=[p for p in actual_props if p not in planned_props],
        provenance={
            "plan_canonical_sha256": _canonical_hash(plan),
            "render_report_canonical_sha256": _canonical_hash(render_report),
            "allowed_presentation_sha256": _canonical_hash(allowed_presentation),
        },
        outcome_fields_used=False,
        input_plan_modified=False,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--design-root", type=Path, required=True)
    parser.add_argument("--out-root", type=Path, required=True)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    records, audits, counts = [], [], Counter()
    for family in inventory["families"]:
        card = json.loads((args.design_root / f"{family['family_id']}.json").read_text())
        for sample in family["samples"]:
            for design in card["variants"]:
                result = generate_prompt(
                    sample["prompt"], design, family=family["family_id"], sample=sample["sample_id"]
                )
                result.update(
                    family=family["family_id"], sample=sample["sample_id"], variant=design["index"]
                )
                records.append(result)
                counts["verbatim_preserved"] += result["natural_prompt_audit"][
                    "source_instruction_verbatim"
                ]
                counts["background_presentation_overrides"] += bool(
                    result["natural_prompt_audit"]["background_presentation_override"]
                )
        audits.append(
            {
                "family": family["family_id"],
                "samples": len(family["samples"]),
                "designs": len(card["variants"]),
                "distinct_source_prompts": len({s["prompt"] for s in family["samples"]}),
                "distinct_task_fit": len({d["task_fit"] for d in card["variants"]}),
                "task_fit_used_in_prompt": False,
            }
        )
    args.out_root.mkdir(parents=True, exist_ok=True)
    (args.out_root / "natural-prompts.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    )
    report = {
        "schema": "natural-prompt-audit/v1",
        "families": len(audits),
        "source_samples": sum(a["samples"] for a in audits),
        "designs": sum(a["designs"] for a in audits),
        "prompt_artifacts": len(records),
        **dict(counts),
        "query_rewrites": 0,
        "answer_state_reads": 0,
        "status": "catalog_precompile; compiler must regenerate after final actor binding",
        "families_audited": audits,
    }
    (args.out_root / "natural-prompt-audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "families_audited"}, indent=2))


if __name__ == "__main__":
    main()
