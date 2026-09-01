#!/usr/bin/env python3
"""Prepare clean photographic plates for the deterministic physical smoke test.

Only pixels occupied by the original task objects are removed.  The natural scene is
otherwise copied byte-for-byte.  The replacement objects are rendered by Blender, so a
diffusion model never touches a billiard-ball or domino neighbourhood.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import cv2
import numpy as np

FAMILIES = ("O-15", "O-24")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inpaint_o15(plate: np.ndarray, layout: dict) -> tuple[np.ndarray, np.ndarray]:
    """Remove the source ball but retain the real cue and every table pixel."""
    obj = next(item for item in layout["objects"] if item["name"] == "ball")
    cx, cy = (int(round(value)) for value in obj["centroid"])
    x0, y0, x1, y1 = obj["bbox"]
    radius = max(x1 - x0, y1 - y0) // 2 + 10
    mask = np.zeros(plate.shape[:2], dtype=np.uint8)
    cv2.circle(mask, (cx, cy), radius - 2, 255, -1, lineType=cv2.LINE_AA)
    # Inpainting pulled the nearby black cushion into this hole.  Clone an equal-size
    # patch of intact felt from 45 pixels to the right instead; Poisson blending only
    # reconciles its boundary.  The source and target are the same photographed cloth.
    donor = plate[
        cy - radius : cy + radius + 1,
        cx + 45 - radius : cx + 45 + radius + 1,
    ].copy()
    patch_mask = np.zeros(donor.shape[:2], dtype=np.uint8)
    cv2.circle(
        patch_mask,
        (radius, radius),
        radius - 2,
        255,
        -1,
        lineType=cv2.LINE_AA,
    )
    clean = cv2.seamlessClone(donor, plate, patch_mask, (cx, cy), cv2.NORMAL_CLONE)
    return clean, mask


def inpaint_o24(plate: np.ndarray, layout: dict) -> tuple[np.ndarray, np.ndarray]:
    """Remove only the two falling dominoes and their baked contact shadows."""
    mask = np.zeros(plate.shape[:2], dtype=np.uint8)
    for obj in layout["objects"]:
        if int(obj.get("index", -1)) not in layout["expected"]["fallen"]:
            continue
        x0, y0, x1, y1 = (int(value) for value in obj["bbox"])
        x0, x1, y0, y1 = x0 - 16, x1 + 16, y0 - 12, y1 + 24
        cv2.rectangle(mask, (x0, y0), (x1, y1), 255, -1)
        width = x1 - x0 + 1
        height = y1 - y0 + 1
        # The wide gap between dominoes 2 and 3 is an object-free photograph of the same
        # wall/table cross-section.  Copy it horizontally, correct its broad illumination,
        # and feather ten pixels at the boundary.  This removes the original blue object
        # and shadow without inventing texture or mixing wall colour into the tabletop.
        donor_x = 240
        donor = plate[y0 : y1 + 1, donor_x : donor_x + width].copy()
        target_border = np.concatenate(
            (plate[y0 : y1 + 1, x0 - 5 : x0], plate[y0 : y1 + 1, x1 + 1 : x1 + 6]),
            axis=1,
        )
        donor_border = np.concatenate((donor[:, :5], donor[:, -5:]), axis=1)
        delta = np.median(target_border.reshape(-1, 3), axis=0) - np.median(
            donor_border.reshape(-1, 3), axis=0
        )
        donor = np.clip(donor.astype(np.float32) + delta, 0, 255).astype(np.uint8)
        yy, xx = np.mgrid[:height, :width]
        edge = np.minimum.reduce((xx, yy, width - 1 - xx, height - 1 - yy)).astype(np.float32)
        alpha = np.clip(edge / 10.0, 0.0, 1.0)[..., None]
        plate[y0 : y1 + 1, x0 : x1 + 1] = (
            donor * alpha + plate[y0 : y1 + 1, x0 : x1 + 1] * (1.0 - alpha)
        ).astype(np.uint8)
    clean = plate
    return clean, mask


def main() -> None:
    args = parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    for family in FAMILIES:
        source_dir = args.input_root / family
        plate_path = source_dir / "images" / "plate.png"
        layout_path = source_dir / "layout.json"
        plate = cv2.imread(str(plate_path), cv2.IMREAD_COLOR)
        if plate is None:
            raise FileNotFoundError(plate_path)
        layout = json.loads(layout_path.read_text())
        if family == "O-15":
            clean, mask = inpaint_o15(plate, layout)
        else:
            clean, mask = inpaint_o24(plate, layout)

        destination = args.output_root / family
        destination.mkdir(parents=True, exist_ok=True)
        clean_path = destination / "clean_plate.png"
        mask_path = destination / "removed_source_objects.png"
        frozen_layout_path = destination / "layout.json"
        temporal_reference_path = destination / "abstract_ground_truth.mp4"
        if not cv2.imwrite(str(clean_path), clean):
            raise RuntimeError(f"failed to write {clean_path}")
        if not cv2.imwrite(str(mask_path), mask):
            raise RuntimeError(f"failed to write {mask_path}")
        shutil.copy2(layout_path, frozen_layout_path)
        shutil.copy2(source_dir / "abstract" / "ground_truth.mp4", temporal_reference_path)
        (destination / "contract.json").write_text(
            json.dumps(
                {
                    "family": family,
                    "variant": layout["variant"],
                    "answer": layout["answer"],
                    "plate": str(plate_path),
                    "plate_sha256": sha256(plate_path),
                    "layout": str(layout_path),
                    "layout_sha256": sha256(layout_path),
                    "frozen_layout": str(frozen_layout_path),
                    "temporal_reference": str(temporal_reference_path),
                    "clean_plate": str(clean_path),
                    "clean_plate_sha256": sha256(clean_path),
                    "removed_source_pixels": int(np.count_nonzero(mask)),
                    "construction": (
                        "photographic plate with source task-object pixels removed; "
                        "all replacement objects and motion are deterministic 3D"
                    ),
                },
                indent=2,
            )
            + "\n"
        )
        print(f"prepared {family}: {clean_path}")


if __name__ == "__main__":
    main()
