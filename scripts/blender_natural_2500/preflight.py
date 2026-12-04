#!/usr/bin/env python3
"""Namespace CPU-only compilation and procedural-actor acceptance audit.

Run with Blender's Python (no scene render, no GPU). The default covers the exact
reference footprint used by the engine when resolving each binding. --frames all
also checks every present source frame, including changing nonrigid silhouettes.
This cannot certify natural appearance, physics, motion answers, or encoded output.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path


class ReferenceMasks:
    """Load only the requested packed row into each LayerData.

    A recovered track can encode T full-canvas packed masks. Keeping every T-row
    array resident for thousands of tiny tracks is wasteful for reference-only
    acceptance. NPZ headers give the real shape; selected rows are copied so a
    one-frame view never retains the entire decompressed track array.
    """

    def __init__(self, archive, np):
        self.archive, self.np = archive, np

    def __contains__(self, key):
        return key in self.archive

    def __getitem__(self, key):
        owner = self

        class PackedRow:
            def __init__(self):
                with owner.archive.zip.open(key + ".npy") as stream:
                    version = owner.np.lib.format.read_magic(stream)
                    self.shape, _, _ = owner.np.lib.format._read_array_header(stream, version)
                self.ndim = len(self.shape)

            def __getitem__(self, index):
                return owner.archive[key][index].copy()

        return PackedRow()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", type=Path, required=True)
    parser.add_argument("--campaign-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, default=Path("/tmp/bn2500-preflight"))
    parser.add_argument("--families", help="Optional comma-separated family subset")
    parser.add_argument("--samples", help="Optional comma-separated zero-padded sample IDs")
    parser.add_argument("--frames", choices=("reference", "all"), default="reference")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else None)
    namespace = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not namespace.exists() or namespace.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("Acceptance preflight must run in namespace svcl-self-improve")
    root = args.bundle_root
    # The base engine owns its module named environments; the campaign module of
    # the same name is loaded under a different alias by render.py.
    sys.path[:0] = [str(root / "scripts/bench500"), str(root / "scripts/blender_natural_2500")]
    import actors
    import archetypes as arch
    import blender_engine as engine
    import engine_geometry as eg
    import numpy as np
    import real_objects

    compiler_spec = importlib.util.spec_from_file_location(
        "natural_campaign_compiler", root / "scripts/blender_natural_2500/compile.py"
    )
    compiler = importlib.util.module_from_spec(compiler_spec)
    compiler_spec.loader.exec_module(compiler)
    real_objects.register(arch.REGISTRY)
    actors.register()
    args.out.mkdir(parents=True, exist_ok=True)
    args.scratch.mkdir(parents=True, exist_ok=True)
    designs = sorted((root / "configs/blender_natural_2500/families").glob("*.json"))
    inventory_path = root / "configs/blender_natural_2500/inventory.json"
    if not inventory_path.exists():
        inventory_path = (
            root / "outputs/blender-natural-2500-20260917/planning/family-inventory.json"
        )
    inventory = json.loads(inventory_path.read_text())
    prompts = {
        (family["family_id"], sample["sample_id"]): sample["prompt"]
        for family in inventory["families"]
        for sample in family["samples"]
    }
    selected = set(args.families.split(",")) if args.families else None
    selected_samples = set(args.samples.split(",")) if args.samples else None
    summary = {
        "schema": "blender-natural-2500-actor-preflight/v1",
        "namespace": "svcl-self-improve",
        "started_unix": time.time(),
        "status": "running",
        "footprint_frames": args.frames,
        "scope": "compiler and source-bound procedural actor acceptance only",
        "semantic_certification": False,
        "visual_quality_certification": False,
        "render_performed": False,
        "expected_samples": sum(
            1
            for family, sample in prompts
            if (selected is None or family in selected)
            and (selected_samples is None or sample in selected_samples)
        ),
        "samples": 0,
        "units": 0,
        "bindings_checked": 0,
        "footprints_checked": 0,
        "statuses": {},
        "failures": [],
        "code_sha256": {
            name: sha(
                Path(__file__)
                if name == "preflight.py"
                else root / "scripts/blender_natural_2500" / name
            )
            for name in ("compile.py", "actors.py", "round_actors.py", "preflight.py")
        },
        "overrides_sha256": sha(root / "configs/blender_natural_2500/unbound-overrides.json"),
    }
    counts = Counter()
    journal = (args.out / "units.jsonl").open("w")
    for design in designs:
        family = design.stem
        if selected is not None and family not in selected:
            continue
        for sample_number in range(5):
            sample = f"{sample_number:05d}"
            if selected_samples is not None and sample not in selected_samples:
                continue
            state_path = args.campaign_root / "state" / family / sample / "state.json"
            if not state_path.exists():
                state_path = (
                    Path("/outputs/bench500-blender/state") / family / sample / "state.json"
                )
            plan_dir = args.scratch / "plans" / family / sample
            try:
                compiled = compiler.compile_sample(
                    state_path, design, plan_dir, prompts[(family, sample)]
                )
                state = json.loads(state_path.read_text())
                state_hash = sha(state_path)
                mapping = eg.PlaneMapping(state["width"], state["height"])
                masks = np.load(state_path.with_name("masks.npz"))
                with masks:
                    # Decode each NPZ member once. Variant-specific mark presentation
                    # changes only the shallow layer wrapper, never the source arrays.
                    raw_layers = []
                    reference_footprints = {}
                    layers = []
                    by_id = {}
                    raw_layers = engine.load_layers(
                        state,
                        ReferenceMasks(masks, np) if args.frames == "reference" else masks,
                        mapping,
                    )
                    reference_footprints = {}
                    for result in compiled:
                        plan = json.loads(Path(result["plan"]).read_text())
                        variant = int(plan["domain_index"])
                        unit = {
                            "family": family,
                            "sample": sample,
                            "variant": variant,
                            "state_sha256": state_hash,
                            "plan_sha256": sha(result["plan"]),
                            "status": "accepted",
                            "failures": [],
                        }
                        if plan.get("status") != "ready":
                            unit.update(status="compile_refused", refusals=result["refusals"])
                        elif plan.get("natural_renderer", "render.py") != "render.py":
                            unit.update(
                                status="bespoke_contract_required",
                                renderer=plan["natural_renderer"],
                            )
                        else:
                            layers = [copy.copy(layer) for layer in raw_layers]
                            for layer in layers:
                                layer.merge = []
                                layer._presented_cache = {}
                            specs, _ = engine.normalise_bindings(plan, layers)
                            engine.apply_mark_presentation(layers, specs)
                            by_id = {layer.id: layer for layer in layers}
                            for spec in specs:
                                layer = by_id[spec.layer]
                                frames = (
                                    layer.present_frames()
                                    if args.frames == "all" and layer.kind != "static"
                                    else [layer.reference_frame()]
                                )
                                actor = arch.REGISTRY.get(spec.archetype)
                                summary["bindings_checked"] += 1
                                for frame in frames:
                                    footprint_key = (
                                        layer.id,
                                        frame,
                                        json.dumps(spec.presentation, sort_keys=True),
                                    )
                                    if args.frames == "reference":
                                        if footprint_key not in reference_footprints:
                                            reference_footprints[footprint_key] = layer.footprint(
                                                frame
                                            )
                                        fp = reference_footprints[footprint_key]
                                    else:
                                        fp = layer.footprint(frame)
                                    summary["footprints_checked"] += 1
                                    try:
                                        reason = (
                                            actor.accepts(fp)
                                            if actor is not None
                                            else "requested actor is absent from registry"
                                        )
                                    except Exception as exc:
                                        reason = f"{type(exc).__name__}: {exc}"
                                    if reason:
                                        failure = {
                                            "layer": layer.id,
                                            "element": spec.element,
                                            "actor": spec.archetype,
                                            "frame": frame,
                                            "source_kind": layer.kind,
                                            "shape_class": fp.shape_class,
                                            "source_pixels": int(fp.mask.sum())
                                            if fp.mask is not None
                                            else None,
                                            "outer_rings": sum(not hole for hole in fp.holes),
                                            "holes": sum(fp.holes),
                                            "layer_sha256": hashlib.sha256(
                                                json.dumps(
                                                    layer.entry,
                                                    sort_keys=True,
                                                    separators=(",", ":"),
                                                ).encode()
                                            ).hexdigest(),
                                            "reason": reason,
                                        }
                                        unit["failures"].append(failure)
                                        # One counterexample already blocks this binding;
                                        # retain later frames for a targeted follow-up audit.
                                        break
                            if unit["failures"]:
                                unit["status"] = "actor_refused"
                        if unit["status"] in {"actor_refused", "compile_refused"}:
                            summary["failures"].append(unit)
                        counts[unit["status"]] += 1
                        summary["units"] += 1
                        journal.write(json.dumps(unit, allow_nan=False) + "\n")
                        journal.flush()
            except Exception as exc:
                summary["failures"].append(
                    {"family": family, "sample": sample, "error": f"{type(exc).__name__}: {exc}"}
                )
                counts["sample_error"] += 1
            summary["samples"] += 1
            summary["statuses"] = dict(counts)
            summary["updated_unix"] = time.time()
            write(args.out / "report.json", summary)
            print(json.dumps({k: summary[k] for k in ("samples", "units", "statuses")}), flush=True)
    journal.close()
    summary.update(status="complete", finished_unix=time.time())
    summary["expected_units"] = summary["expected_samples"] * 5
    summary["all_expected_samples_visited"] = summary["samples"] == summary["expected_samples"]
    summary["all_expected_units_checked"] = summary["units"] == summary["expected_units"]
    if not summary["all_expected_samples_visited"] or not summary["all_expected_units_checked"]:
        summary["failures"].append({"error": "Coverage incomplete; see per-sample errors"})
    write(args.out / "report.json", summary)
    return int(bool(summary["failures"]))


if __name__ == "__main__":
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
    raise SystemExit(main())
