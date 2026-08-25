"""Backfill missing ``key_points_pixels`` into already-rendered clip manifests.

``build_o39`` published no key points, so every O-39 clip rendered before that fix has
nothing in pixel space for a tracker to anchor on and the trajectory gate correctly
reports it as unmeasured. The points are recoverable without re-rendering: the start cell
is in the clip's own metadata, the final cell is already in the manifest's verification
block, and the camera that produced the render is recorded alongside them.

The projection is re-derived here rather than imported, because the renderer's version
runs inside Blender. It is verified against a manifest that DOES carry key points before
anything is written, so a wrong formula fails loudly instead of silently poisoning the
gate's ground truth.

Example:
    python scripts/themes/backfill_keypoints.py --root /outputs/theme-smoke/v7-video
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

WORLD_SIZE = 10.0

# Height of the marker above the play plane, matching what build_g12 uses for its cells.
CELL_MARKER_Z = 0.18

# The projection must reproduce a known manifest to this many pixels before we trust it.
VERIFY_TOLERANCE_PX = 0.5


def grid_to_world(position: tuple[float, float], size: int) -> tuple[float, float]:
    """Convert a grid cell to world XY.

    Args:
        position: ``(row, col)`` cell index.
        size: Grid dimension.

    Returns:
        World ``(x, y)`` at the cell centre.
    """
    row, col = float(position[0]), float(position[1])
    cell = WORLD_SIZE / size
    return (-WORLD_SIZE / 2 + (col + 0.5) * cell, WORLD_SIZE / 2 - (row + 0.5) * cell)


def world_to_pixel(
    world_xy: tuple[float, float], ortho_scale: float, resolution: tuple[int, int]
) -> list[float]:
    """Project world XY through the straight-down orthographic camera.

    Args:
        world_xy: World ``(x, y)``.
        ortho_scale: The camera's ``ortho_scale``, which differs per family.
        resolution: Render ``(width, height)`` in pixels.

    Returns:
        ``[x, y]`` in pixels with the image origin top-left.
    """
    width, height = resolution
    return [
        width * (0.5 + world_xy[0] / ortho_scale),
        height * (0.5 - world_xy[1] / ortho_scale),
    ]


def verify_projection(root: Path) -> None:
    """Check the projection against a manifest that already carries key points.

    Args:
        root: Render root to search for a G-12 clip.

    Raises:
        RuntimeError: If no reference manifest is found, or the projection disagrees
            with the one the renderer actually used.
    """
    for manifest_path in sorted(root.rglob("render_manifest.json")):
        manifest = json.loads(manifest_path.read_text())
        if manifest.get("family") != "G-12":
            continue
        points = manifest.get("key_points_pixels") or {}
        cells = manifest.get("verification", {}).get("path_cells")
        if not points.get("start_cell") or not cells:
            continue
        renderer = manifest["renderer"]
        size = (
            int(manifest["verification"]["grid_size"])
            if "grid_size" in manifest["verification"]
            else 10
        )
        expected = points["start_cell"]
        got = world_to_pixel(
            grid_to_world(tuple(cells[0]), size),
            float(renderer["ortho_scale"]),
            tuple(renderer["resolution"]),
        )
        drift = max(abs(a - b) for a, b in zip(expected, got))
        if drift > VERIFY_TOLERANCE_PX:
            raise RuntimeError(
                f"projection disagrees with {manifest_path} by {drift:.2f} px "
                f"(expected {expected}, got {got}); refusing to backfill"
            )
        logger.info("projection verified against %s (max drift %.3f px)", manifest_path, drift)
        return
    raise RuntimeError(f"no G-12 manifest with key points under {root} to verify against")


def start_cell_from_metadata(metadata: dict[str, Any]) -> tuple[int, int] | None:
    """Find the start cell in a clip's metadata.

    Args:
        metadata: Parsed ``metadata.json``.

    Returns:
        The ``(row, col)`` start cell, or None when the metadata does not name one.
    """
    for obj in metadata.get("parameters", {}).get("objects", []):
        if obj.get("symbol") == "start":
            position = obj.get("position")
            if position:
                return (int(position[0]), int(position[1]))
    return None


def backfill(clip_dir: Path) -> str:
    """Add key points to one clip's manifest.

    Args:
        clip_dir: Directory holding ``render_manifest.json`` and ``metadata.json``.

    Returns:
        A short status string.
    """
    manifest_path = clip_dir / "render_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("key_points_pixels"):
        return "already-present"
    metadata = json.loads((clip_dir / "metadata.json").read_text())
    start = start_cell_from_metadata(metadata)
    verification = manifest.get("verification", {})
    goal = verification.get("computed_final_cell")
    size = verification.get("grid_size")
    if start is None or not goal or not size:
        return "insufficient-data"

    renderer = manifest["renderer"]
    if renderer.get("camera", {}).get("mode") != "ortho":
        # The formula here is the straight-down orthographic one; anything else needs the
        # full camera matrix and is not worth guessing at.
        return "not-ortho"
    ortho_scale = float(renderer["ortho_scale"])
    resolution = tuple(renderer["resolution"])

    manifest["key_points_world"] = {
        "start_cell": [*grid_to_world(start, int(size)), CELL_MARKER_Z],
        "goal_cell": [*grid_to_world(tuple(goal), int(size)), CELL_MARKER_Z],
    }
    manifest["key_points_pixels"] = {
        "start_cell": world_to_pixel(grid_to_world(start, int(size)), ortho_scale, resolution),
        "goal_cell": world_to_pixel(grid_to_world(tuple(goal), int(size)), ortho_scale, resolution),
    }
    manifest["key_points_backfilled"] = True
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return "backfilled"


def parse_args() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Render root to walk.")
    parser.add_argument("--family", default="O-39", help="Family to backfill.")
    return parser.parse_args()


def main() -> None:
    """Backfill every clip of the requested family under a render root."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    verify_projection(args.root)

    counts: dict[str, int] = {}
    for manifest_path in sorted(args.root.rglob("render_manifest.json")):
        manifest = json.loads(manifest_path.read_text())
        if manifest.get("family") != args.family:
            continue
        status = backfill(manifest_path.parent)
        counts[status] = counts.get(status, 0) + 1
    logger.info("%s: %s", args.family, counts)


if __name__ == "__main__":
    main()
