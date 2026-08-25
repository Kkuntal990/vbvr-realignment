#!/usr/bin/env python3
"""Gate O-18 photographic plates against material-interface displacement."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--tolerance-px", type=int, default=12)
    parser.add_argument("--report", type=Path)
    return parser.parse_args()


def interface_row(path: Path) -> tuple[int, float]:
    """Locate the dominant full-width horizontal edge near the optical interface."""
    image = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    height = image.shape[0]
    low, high = round(height * 0.43), round(height * 0.55)
    row_gradient = np.abs(np.diff(image, axis=0)).mean(axis=(1, 2))
    row = int(np.argmax(row_gradient[low:high]) + low)
    return row, float(row_gradient[row])


def main() -> None:
    """Validate every O-18 plate under the supplied gallery root."""
    args = parse_args()
    records: list[dict[str, object]] = []
    for plate in sorted(args.root.glob("O-18/*/variants/*/edited_plate.png")):
        source = plate.with_name("first_frame.png")
        if not source.is_file():
            raise FileNotFoundError(source)
        source_row, source_strength = interface_row(source)
        edited_row, edited_strength = interface_row(plate)
        displacement = edited_row - source_row
        records.append(
            {
                "variant": plate.parent.name,
                "source_interface_row": source_row,
                "edited_interface_row": edited_row,
                "displacement_px": displacement,
                "source_edge_strength": source_strength,
                "edited_edge_strength": edited_strength,
                "status": "PASS" if abs(displacement) <= args.tolerance_px else "FAIL",
            }
        )
    if not records:
        raise RuntimeError(f"no O-18 plates found under {args.root}")
    report = {
        "family": "O-18",
        "gate": "material-interface registration",
        "tolerance_px": args.tolerance_px,
        "status": "PASS" if all(row["status"] == "PASS" for row in records) else "FAIL",
        "variants": records,
    }
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.report:
        args.report.write_text(rendered + "\n")
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
