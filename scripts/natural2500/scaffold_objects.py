#!/usr/bin/env python3
"""Scaffold `bench500-object/v1` descriptors and a per-object work order from the vocabulary.

The catalogue entry is the builder's spec, so this turns each `vocab/objects.json` entry into the
descriptor the compiler and gates read, plus a work-order markdown naming exactly what geometry the
`RealObject` subclass has to produce. Descriptors that already exist are left alone unless
``--overwrite`` is given: several were hand-tuned during the real-v2 pilot.

Example:
    python scripts/natural2500/scaffold_objects.py \
        --vocab outputs/blender-natural-2500-20260917/vocab/objects.json \
        --objects configs/bench500/objects \
        --work-order outputs/blender-natural-2500-20260917/allocation/object_work_order.md
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CAMERAS = ("top_down", "oblique_low", "side")
IOU_DEFAULT = {"top_down": 0.92, "oblique_low": 0.85, "side": 0.92}
SIZE_AXIS = {
    "disc": "diameter",
    "dot": "diameter",
    "ring": "diameter",
    "ball": "diameter",
    "square": "side",
    "rect": "long",
    "triangle": "long",
    "polygon": "diameter",
    "line": "stroke",
    "point": "diameter",
    "grid": "long",
    "region": "long",
    "text": "long",
    "container": "diameter",
    "agent": "long",
    "arrow": "long",
}
ROUGHNESS_DEFAULT = 0.5
# The catalogue headings name shapes more finely than the recovered state does; a footprint class
# outside extract_state.SHAPE_CLASSES is rejected by validate_objects.py, so every heading maps
# onto one of the fourteen classes the state can actually produce.
STATE_CLASS = {
    "annulus": "ring", "point": "dot", "segment": "line", "board": "grid", "zone": "region",
    "numeral": "text", "digit": "text", "container": "disc", "tube": "disc", "ball": "disc",
    "agent": "rect", "vehicle": "rect",
}
# The v1 engine's archetype vocabulary is what a new procedural object is *built on*; the
# validator refuses anything else, and a structure may only sit on the flat/relief archetypes.
BASE_ARCHETYPE = {
    "solid": "extruded_slab",
    "flat_item": "extruded_slab",
    "mark": "decal_paint",
    "light": "emissive_light",
    "fluid": "liquid_fill",
    "structure": "extruded_slab",
}
KIND_FOR_CLASS = {
    "line": "mark",
    "arrow": "mark",
    "text": "flat_item",
    "region": "structure",
    "grid": "structure",
}
# Only the eight kinds the descriptor validator knows; each carries a dynamics profile the
# validator enforces, so the scaffold must emit the right one or every new descriptor fails.
KIND_DYNAMICS: dict[str, dict[str, Any]] = {
    "solid": {"translate": True, "rotate": True, "scale": False, "recolour": False,
              "appear": "edge_only", "vanish": "edge_or_pocket", "overlap": "forbid", "stack": False},
    "flat_item": {"translate": True, "rotate": True, "scale": False, "recolour": False,
                  "appear": "placed", "vanish": "placed", "overlap": "stack", "stack": True},
    "mark": {"translate": False, "rotate": False, "scale": False, "recolour": False,
             "appear": "drawn", "vanish": False, "overlap": "penetrable", "stack": False},
    "light": {"translate": False, "rotate": False, "scale": False, "recolour": True,
              "appear": "fade", "vanish": "fade", "overlap": "penetrable", "stack": False},
    "fluid": {"translate": True, "rotate": False, "scale": True, "recolour": False,
              "appear": "fade", "vanish": "fade", "overlap": "merge", "stack": False},
    "structure": {"translate": False, "rotate": False, "scale": False, "recolour": False,
                  "appear": False, "vanish": False, "overlap": "forbid", "stack": False},
}


def height_ratio(size: dict[str, float]) -> float:
    """Height over the footprint short side."""
    w, d, h = (float(size.get(k, 0.0)) for k in ("w", "d", "h"))
    short = min(x for x in (w, d) if x > 0) if (w > 0 and d > 0) else max(w, d, 1e-6)
    return round(max(h, 1e-4) / max(short, 1e-6), 4)


def descriptor(entry: dict[str, Any]) -> dict[str, Any]:
    """Build one descriptor from a vocabulary entry."""
    classes = [STATE_CLASS.get(c, c) for c in (entry.get("shape_classes") or ["rect"])]
    classes = list(dict.fromkeys(classes))
    size = entry.get("size_m") or {}
    nominal = max(float(size.get("w", 0.05)), float(size.get("d", 0.05)), float(size.get("h", 0.05)))
    axis = SIZE_AXIS.get(classes[0], "long")
    views = entry.get("views") or list(CAMERAS)
    colourable = bool(entry.get("colourable", True))
    kind = KIND_FOR_CLASS.get(classes[0], "solid")
    rough = float(entry.get("roughness", ROUGHNESS_DEFAULT))
    return {
        "schema": "bench500-object/v1",
        "key": entry["key"],
        "name": entry.get("name", entry["key"].replace("_", " ")),
        "kind": kind,
        "build": {
            "kind": "param",
            "archetype": BASE_ARCHETYPE.get(kind, "extruded_slab"),
            "recipe": "; ".join(entry.get("construction", []))[:600],
            "features": (entry.get("build") or {}).get("features", []),
        },
        "footprint": {
            cam: (
                {"class": classes[0], "iou": IOU_DEFAULT[cam], "aspect": [1.0, 1.3]}
                if cam in views
                else None
            )
            for cam in CAMERAS
        },
        "size_m": {
            "axis": axis,
            "nominal": round(nominal, 5),
            "min": round(nominal * 0.8, 5),
            "max": round(nominal * 1.25, 5),
            "variability": "continuous",
        },
        "height_ratio": 0.0 if kind in {"mark", "light"} else height_ratio(size),
        "colour": {
            "colourable": colourable,
            "region": entry.get("colour_region", "body"),
            "visible_fraction": {
                cam: (0.95 if cam == "top_down" else 0.88) for cam in CAMERAS if cam in views
            },
            "finish": "satin" if rough < 0.4 else "matte",
            "roughness": rough,
            "highlight_fraction": 0.05,
            "metallic": 0.0,
            "hues": "any",
            "white_ok": True,
            "black_ok": True,
            "pastel_ok": True,
            "contrast_carrier": entry.get("carrier", "none"),
        },
        "heading": entry.get("heading", "none"),
        "symmetry": entry.get("symmetry", 0),
        "dynamics": dict(KIND_DYNAMICS.get(kind, KIND_DYNAMICS["solid"])),
        "roles_ok": entry.get("roles_ok", ["mover", "static"]),
        "envs": entry.get("environments", []),
        "frame_m": [round(nominal * 5, 3), round(nominal * 60, 3)],
        # Nothing here is filled by hand: measure_model.py is the only writer (SPEC D12).
        "measured": {
            "gate_version": None,
            "tool": None,
            "view_class": None,
            "albedo_lab": None,
            "roughness_min": None,
            "top_fill": None,
            "top_mean_rgb": None,
            "anchor": None,
            "faces": None,
            "bbox_m": None,
            "derived": [],
        },
        "provenance": {
            "source": "param",
            "source_id": None,
            "licence": None,
            "url": entry.get("size_reference_url"),
            "author": None,
            "attribution": None,
            "sha256": None,
            "fetched": None,
            "generated": False,
            "modified": "",
        },
        "notes": entry.get("notes", "") + (
            f" Size after: {entry['size_reference']}." if entry.get("size_reference") else ""
        ),
    }


def work_order(entries: list[dict[str, Any]], existing: set[str]) -> str:
    """Per-object build sheet for the implementation wave."""
    lines = [
        "# natural-2500 — object build sheet",
        "",
        "One row per catalogue object. `status` is `new` when no builder exists yet. Implement",
        "against `docs/natural-2500/BUILDER-BRIEF.md`: an `ObjectSpec` in",
        "`scripts/bench500/real_object_shapes.py` `CATALOGUE`, a `RealObject` subclass in",
        "`scripts/bench500/real_objects.py` implementing `build_mesh`, a descriptor in",
        "`configs/bench500/objects/`, a unit test, and a clean pass of the Blender smoke test.",
        "",
    ]
    for e in sorted(entries, key=lambda x: (x.get("kind", ""), x["key"])):
        status = "existing" if e["key"] in existing else "**new**"
        size = e.get("size_m") or {}
        dims = " x ".join(str(size.get(k)) for k in ("w", "d", "h") if size.get(k) is not None)
        lines += [
            f"## `{e['key']}` — {e.get('name', '')} ({status})",
            "",
            f"- kind `{e.get('kind')}` · shape classes {', '.join(e.get('shape_classes', []))}"
            f" · {dims} m" + (f" (after {e['size_reference']})" if e.get("size_reference") else ""),
            f"- primitive `{(e.get('build') or {}).get('primitive', '?')}`"
            f" · features {', '.join((e.get('build') or {}).get('features', [])) or 'none'}",
            f"- environments: {', '.join(e.get('environments', [])) or 'any'}",
            "- construction to build:",
        ]
        for c in e.get("construction", []):
            lines.append(f"  - {c}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    """Write descriptors and the work order."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocab", type=Path, required=True)
    ap.add_argument("--objects", type=Path, required=True)
    ap.add_argument("--work-order", type=Path)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    entries = json.loads(args.vocab.read_text())["objects"]
    args.objects.mkdir(parents=True, exist_ok=True)
    existing = {p.stem for p in args.objects.glob("*.json")}
    written, kept = 0, 0
    for entry in entries:
        path = args.objects / f"{entry['key']}.json"
        if path.exists() and not args.overwrite:
            kept += 1
            continue
        path.write_text(json.dumps(descriptor(entry), indent=1) + "\n")
        written += 1
    logger.info("descriptors: %d written, %d already present", written, kept)
    if args.work_order:
        args.work_order.parent.mkdir(parents=True, exist_ok=True)
        args.work_order.write_text(work_order(entries, existing))
        new = sum(1 for e in entries if e["key"] not in existing)
        logger.info("work order: %s (%d objects, %d new)", args.work_order, len(entries), new)


if __name__ == "__main__":
    main()
