#!/usr/bin/env python3
"""Validate an edited O-39 plate against the latent maze grid.

The gate samples the centre of every logical cell after projecting the renderer's
orthographic camera into the edited image.  Corn has positive green excess while the
compacted-earth corridors do not, so a threshold fitted between the two ground-truth
class medians recovers the edited topology without assuming the renderer's RGB values.
Start and goal cells are excluded because their physical markers intentionally occlude
the underlying class.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PIL import Image

WORLD_SIZE = 10.0


@dataclass(frozen=True)
class CellMismatch:
    """One logical cell whose visual class disagrees with the latent grid."""

    row: int
    col: int
    expected: str
    predicted: str
    vegetation_score: float
    border: bool


@dataclass(frozen=True)
class PlateReport:
    """Machine-readable result for one edited plate."""

    plate: str
    grid_size: int
    cells_scored: int
    cells_correct: int
    agreement: float
    wall_median_score: float
    corridor_median_score: float
    threshold: float
    ignored_object_cells: list[list[int]]
    mismatches: list[CellMismatch]
    border_only_mismatches: bool
    passed: bool

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-ready report."""
        data = asdict(self)
        data["mismatches"] = [asdict(item) for item in self.mismatches]
        return data


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plate", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--minimum-agreement", type=float, default=0.99)
    parser.add_argument(
        "--allow-border-mismatch",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Allow classification ambiguity only in the outermost grid cells.",
    )
    return parser.parse_args()


def cell_patch(
    image: np.ndarray,
    row: int,
    col: int,
    size: int,
    resolution: int,
    ortho_scale: float,
) -> np.ndarray:
    """Return the centre patch for one logical maze cell."""
    cell_world = WORLD_SIZE / size
    world_x = -WORLD_SIZE / 2 + (col + 0.5) * cell_world
    world_y = WORLD_SIZE / 2 - (row + 0.5) * cell_world
    px = resolution * (0.5 + world_x / ortho_scale)
    py = resolution * (0.5 - world_y / ortho_scale)
    cell_pixels = resolution * cell_world / ortho_scale
    radius = max(3, int(cell_pixels * 0.22))
    return image[
        max(0, int(py) - radius) : min(resolution, int(py) + radius + 1),
        max(0, int(px) - radius) : min(resolution, int(px) + radius + 1),
    ]


def vegetation_score(patch: np.ndarray) -> float:
    """Measure green excess, which separates corn from brown earth."""
    pixels = patch.astype(float)
    return float(np.mean(pixels[..., 1] - (pixels[..., 0] + pixels[..., 2]) / 2))


def object_cells(metadata: dict[str, object]) -> set[tuple[int, int]]:
    """Resolve cells whose marker or agent occludes the maze substrate."""
    cells: set[tuple[int, int]] = set()
    parameters = metadata["parameters"]
    assert isinstance(parameters, dict)
    objects = parameters["objects"]
    assert isinstance(objects, list)
    for item in objects:
        assert isinstance(item, dict)
        if item.get("symbol") not in {"start", "end"}:
            continue
        position = item.get("position")
        if isinstance(position, list) and len(position) == 2:
            cells.add((int(position[0]), int(position[1])))
    return cells


def validate_plate(
    plate_path: Path,
    metadata_path: Path,
    manifest_path: Path,
    minimum_agreement: float,
    allow_border_mismatch: bool,
) -> PlateReport:
    """Validate a plate and return its topology report."""
    metadata = json.loads(metadata_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("family") != "O-39":
        raise ValueError(f"expected O-39 manifest, got {manifest.get('family')!r}")

    grid = np.asarray(metadata["parameters"]["grid"], dtype=int)
    if grid.ndim != 2 or grid.shape[0] != grid.shape[1]:
        raise ValueError(f"expected a square grid, got {grid.shape}")
    size = int(grid.shape[0])
    renderer = manifest["renderer"]
    resolution = int(renderer["resolution"][0])
    if int(renderer["resolution"][1]) != resolution:
        raise ValueError("O-39 plate gate currently requires a square render")
    ortho_scale = float(renderer["ortho_scale"])
    image = np.asarray(
        Image.open(plate_path)
        .convert("RGB")
        .resize((resolution, resolution), Image.Resampling.LANCZOS)
    )

    ignored = object_cells(metadata)
    scores: dict[tuple[int, int], float] = {}
    for row in range(size):
        for col in range(size):
            scores[(row, col)] = vegetation_score(
                cell_patch(image, row, col, size, resolution, ortho_scale)
            )

    wall_scores = [
        value for cell, value in scores.items() if cell not in ignored and grid[cell] == 0
    ]
    corridor_scores = [
        value for cell, value in scores.items() if cell not in ignored and grid[cell] == 1
    ]
    wall_median = float(np.median(wall_scores))
    corridor_median = float(np.median(corridor_scores))
    if wall_median <= corridor_median:
        raise RuntimeError(
            "vegetation polarity is inverted or inseparable: "
            f"wall={wall_median:.3f}, corridor={corridor_median:.3f}"
        )
    threshold = (wall_median + corridor_median) / 2

    mismatches: list[CellMismatch] = []
    correct = 0
    for (row, col), score in scores.items():
        if (row, col) in ignored:
            continue
        expected_wall = grid[row, col] == 0
        predicted_wall = score > threshold
        if predicted_wall == expected_wall:
            correct += 1
            continue
        mismatches.append(
            CellMismatch(
                row=row,
                col=col,
                expected="wall" if expected_wall else "corridor",
                predicted="wall" if predicted_wall else "corridor",
                vegetation_score=round(score, 4),
                border=row in {0, size - 1} or col in {0, size - 1},
            )
        )

    scored = size * size - len(ignored)
    agreement = correct / scored
    border_only = bool(mismatches) and all(item.border for item in mismatches)
    passed = agreement >= minimum_agreement and (
        not mismatches or (allow_border_mismatch and border_only)
    )
    return PlateReport(
        plate=str(plate_path),
        grid_size=size,
        cells_scored=scored,
        cells_correct=correct,
        agreement=round(agreement, 6),
        wall_median_score=round(wall_median, 4),
        corridor_median_score=round(corridor_median, 4),
        threshold=round(threshold, 4),
        ignored_object_cells=[list(cell) for cell in sorted(ignored)],
        mismatches=mismatches,
        border_only_mismatches=border_only,
        passed=passed,
    )


def main() -> None:
    """Validate the requested plate and write its report."""
    args = parse_args()
    report = validate_plate(
        args.plate,
        args.metadata,
        args.manifest,
        args.minimum_agreement,
        args.allow_border_mismatch,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
    print(json.dumps(report.to_dict(), indent=2))
    if not report.passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
