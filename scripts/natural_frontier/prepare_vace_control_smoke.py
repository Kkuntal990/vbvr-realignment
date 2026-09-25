#!/usr/bin/env python3
"""Build a two-item VACE smoke with new photo anchors and the original full GT controls."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

SELECTIONS = {
    "O-18": "optical_gel",
    "O-32": "tabletop_raceway",
}

COPY_AS_IS = (
    "abstract_first.png",
    "abstract_final.png",
    "abstract_ground_truth.mp4",
    "abstract_ground_truth_browser.mp4",
    "control_padded.mp4",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--o18-anchor", type=Path, required=True)
    parser.add_argument("--o32-anchor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def prepare_item(
    baseline_root: Path, output: Path, family: str, variant: str, anchor: Path
) -> dict[str, Any]:
    source = baseline_root / family / "00" / "variants" / variant
    destination = output / family / "00" / "variants" / variant
    if not anchor.is_file():
        raise FileNotFoundError(anchor)
    destination.mkdir(parents=True, exist_ok=True)

    for name in COPY_AS_IS:
        path = source / name
        if not path.is_file():
            raise FileNotFoundError(path)
        shutil.copy2(path, destination / name)

    baseline_reference = source / "reference.png"
    shutil.copy2(baseline_reference, destination / "previous_reference.png")
    shutil.copy2(anchor, destination / "reference.png")

    item = json.loads((source / "smoke_spec.json").read_text())
    item["reference_sha256"] = sha256(destination / "reference.png")
    item["previous_reference_sha256"] = sha256(destination / "previous_reference.png")
    item["reference_editor"] = "Codex built-in high-fidelity image edit"
    item["conditioning_contract"] = {
        "first_frame": "reference.png",
        "motion_control": "control_padded.mp4 (full abstract VBVR ground truth)",
        "text": "prompt and negative_prompt in this manifest item",
    }
    (destination / "smoke_spec.json").write_text(json.dumps(item, indent=2) + "\n")
    return item


def main() -> None:
    args = parse_args()
    anchors = {"O-18": args.o18_anchor, "O-32": args.o32_anchor}
    items = [
        prepare_item(
            args.baseline_root,
            args.output,
            family,
            variant,
            anchors[family],
        )
        for family, variant in SELECTIONS.items()
    ]
    manifest = {
        "model_id": "alibaba-pai/Wan2.2-VACE-Fun-A14B",
        "resolution": 512,
        "fps": 16,
        "design": "photo first frame + complete abstract GT VACE control + natural prompt",
        "items": items,
    }
    (args.output / "smoke_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"prepared {len(items)} items at {args.output}")


if __name__ == "__main__":
    main()
