"""Animate a hand-edited natural first frame into a full item-matched clip.

For families whose background never moves, generation is the wrong tool. O-39's scene is
completely static: the only things that change across a clip are the agent's position and
which route lamps have been lit. Asking a video model to regenerate the whole frame every
step risks the maze itself -- measured, when DiffusionRenderer erased it outright -- to
animate two small things we already know exactly.

So this composites instead. The edited frame supplies appearance; the simulator's own path
and timeline supply motion. Geometry cannot drift, because nothing regenerates it.

It also REPAIRS a leak the editor introduced. Ground truth lights route lamps one at a time
as the agent reaches them, and frame 0 has none lit. The returned edit had 80 lamps burning
across the whole field, which in this family hands over the route. Every editor lamp is
masked out here and re-lit on the true schedule.

There are two ways to supply the moving object, and they are not equally good.

SPRITE MODE (no ``--agent-layer``) cuts the vehicle out of the edited plate and re-stamps
that sprite along the route. It is self-contained and it is structurally limited: the
subject is 28 pixels of flat 2D cut-out, so it has no cast shadow, lays no tracks in the
soil and cannot respond to the scene's light. The one thing that MOVES is the one thing
that reads as pasted on, and no amount of feathering fixes that -- the soft ellipse under
the sprite is a stand-in for a shadow, not a shadow.

LAYER MODE (``--agent-layer DIR``) takes the moving object from Blender instead. The
renderer draws the vehicle, its real cast shadow and the tyre ruts it has laid down so
far over transparent film, using the same camera, lighting and trajectory as the render
the plate was edited from; this alpha-composites that RGBA layer over each frame. The
background stays neural, the geometry stays exact -- nothing regenerates it -- and the
moving object finally gets real 3D lighting and real ground contact. The plate is healed
in BOTH modes: the edit ships a vehicle parked on the start cell, and leaving it there
would show two vehicles.

Example:
    python scripts/themes/compose_natural_clip.py \\
        --edited-frame first_frame_edited.png \\
        --metadata metadata.json --manifest render_manifest.json \\
        --agent-layer agent_layer/ \\
        --output natural.mp4
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
import shutil
import subprocess
import tempfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

WORLD_SIZE = 10.0

# The renderer's own pacing, from build_o39: a short hold on the start cell, one frame per
# path step, then a hold on the goal.
INITIAL_HOLD_SECONDS = 0.4
FINAL_HOLD_SECONDS = 0.6
TIMELINE_BUDGET_FRAMES = 96

# Minimum blob size, at 1024 square, for an amber region to be a route LAMP rather than a
# corn tassel. Measured on a real edit: >=25 px isolates exactly the 80 lamps, while a
# threshold of 6 caught 5,134 blobs -- almost all of them tassels.
LAMP_MIN_PIXELS = 25

# Sub-frame samples used to reproduce the renderer's motion blur, and the shutter fraction
# it was rendered with. Sprite mode only: in layer mode the renderer bakes its own blur.
MOTION_BLUR_SAMPLES = 1
SHUTTER = 0.5

# The agent-layer contract: one RGBA frame per clip frame, zero-based, named agent_0000.png
# upward, plus an optional sidecar recording what the layer was rendered with.
AGENT_FRAME_PATTERN = re.compile(r"^agent_(\d{4})\.png$")
AGENT_LAYER_SIDECAR = "agent_layer.json"

# An orthographic scale is written out at float32 precision (11.199999809265137 for 11.2),
# so the sidecar cross-check compares to a tolerance rather than for equality.
ORTHO_SCALE_TOLERANCE = 1e-3


@dataclass
class Geometry:
    """Mapping between grid cells and pixels for one rendered clip.

    Attributes:
        size: Grid dimension.
        resolution: Render resolution in pixels (square).
        ortho_scale: The camera's orthographic scale.
        offset: Sub-frame (dx, dy) correction fitted to the edited image.
    """

    size: int
    resolution: int
    ortho_scale: float
    offset: tuple[float, float] = (0.0, 0.0)

    def cell_to_pixel(self, row: float, col: float) -> tuple[float, float]:
        """Project a (possibly fractional) grid cell to pixels.

        Args:
            row: Grid row, may be fractional for interpolation.
            col: Grid column, may be fractional.

        Returns:
            The (x, y) pixel coordinate of that cell's centre.
        """
        cell = WORLD_SIZE / self.size
        x = -WORLD_SIZE / 2 + (col + 0.5) * cell
        y = WORLD_SIZE / 2 - (row + 0.5) * cell
        px = self.resolution * (0.5 + x / self.ortho_scale + self.offset[0])
        py = self.resolution * (0.5 - y / self.ortho_scale + self.offset[1])
        return px, py

    def pixel_to_cell(self, px: float, py: float) -> tuple[int, int]:
        """Invert :meth:`cell_to_pixel`, giving the cell a pixel falls in.

        Args:
            px: Pixel x.
            py: Pixel y.

        Returns:
            The ``(row, col)`` the pixel lands on, unclamped.
        """
        cell = WORLD_SIZE / self.size
        x = (px / self.resolution - 0.5 - self.offset[0]) * self.ortho_scale
        y = (0.5 + self.offset[1] - py / self.resolution) * self.ortho_scale
        return (
            int(math.floor((WORLD_SIZE / 2 - y) / cell)),
            int(math.floor((x + WORLD_SIZE / 2) / cell)),
        )

    @property
    def cell_px(self) -> float:
        """Side length of one grid cell in pixels."""
        return self.resolution * (WORLD_SIZE / self.size) / self.ortho_scale


@dataclass
class AgentLayer:
    """A validated directory of rendered RGBA agent frames.

    The layer carries the moving object and nothing else -- the vehicle, its real cast
    shadow, and the tyre ruts laid down so far -- over transparent film, rendered with the
    same camera and lighting as the render the plate was edited from.

    Attributes:
        directory: Directory the frames were read from.
        frames: Frame paths ordered by their zero-based clip frame index.
        resolution: Square resolution every frame was verified to have.
        sidecar: Parsed ``agent_layer.json``, or None if the renderer wrote none.
    """

    directory: Path
    frames: list[Path]
    resolution: int
    sidecar: dict[str, Any] | None = None
    offset_px: tuple[float, float] = (0.0, 0.0)

    def frame(self, index: int) -> Image.Image:
        """Load one layer frame, shifted into the edited plate's frame of reference.

        The layer is rendered in the ORIGINAL render's pixel space. ``--offset`` exists
        because an editor's return is not always pixel-aligned with the render it came
        from, and the lamps are already drawn through that correction. Applying it to the
        layer as well is what keeps the vehicle, its ruts and its lamp trail on the same
        maze; without it a fitted offset silently desynchronises them.

        Args:
            index: Zero-based clip frame index.

        Returns:
            The frame as RGBA with STRAIGHT (un-premultiplied) alpha.
        """
        image = Image.open(self.frames[index]).convert("RGBA")
        shift_x, shift_y = self.offset_px
        if shift_x or shift_y:
            # An affine maps output back to input, so the sampling origin moves the
            # opposite way to the image.
            image = image.transform(
                image.size,
                Image.AFFINE,
                (1.0, 0.0, -shift_x, 0.0, 1.0, -shift_y),
                resample=Image.BICUBIC,
            )
        return image

    def to_dict(self) -> dict[str, Any]:
        """Summarise the validated layer.

        Returns:
            A JSON-safe description of what was accepted.
        """
        return {
            "directory": str(self.directory),
            "frame_count": len(self.frames),
            "resolution": self.resolution,
            "sidecar": self.sidecar,
        }


def resolution_pair(value: Any) -> tuple[int, int]:
    """Normalise a resolution field that may be a scalar or a pair.

    Args:
        value: Either a side length or a two-element ``(width, height)`` sequence.

    Returns:
        The resolution as ``(width, height)``.
    """
    if isinstance(value, (list, tuple)):
        return int(value[0]), int(value[1])
    return int(value), int(value)


def load_agent_layer(
    directory: Path,
    *,
    frame_count: int,
    resolution: int,
    fps: int,
    ortho_scale: float,
    identity: dict[str, Any],
) -> AgentLayer:
    """Validate a rendered agent layer against the clip it will be composited onto.

    Every check here fails the run rather than repairing anything. A layer that is short a
    frame, or rendered at a different resolution, misplaces the vehicle relative to the
    maze -- which changes the answer, not the look -- so silently resizing or padding would
    ship a broken item-matched twin.

    Args:
        directory: Directory holding ``agent_XXXX.png`` and an optional sidecar.
        frame_count: Frames the clip will have.
        resolution: Square render resolution of the plate.
        fps: Clip frame rate, cross-checked against the sidecar.
        ortho_scale: The camera's orthographic scale, cross-checked against the sidecar.
        identity: Manifest fields that identify WHICH sample this plate is, checked
            against the sidecar so a layer rendered for another sample is refused.

    Returns:
        The validated layer.

    Raises:
        RuntimeError: If the directory is missing, the frame set does not match the clip
            exactly, a frame has the wrong size or no alpha channel, or a sidecar
            disagrees with the manifest.
    """
    if not directory.is_dir():
        raise RuntimeError(f"agent layer directory does not exist: {directory}")

    indexed: dict[int, Path] = {}
    for path in sorted(directory.iterdir()):
        match = AGENT_FRAME_PATTERN.match(path.name)
        if match:
            indexed[int(match.group(1))] = path
    if len(indexed) != frame_count:
        raise RuntimeError(
            f"agent layer {directory} holds {len(indexed)} agent_XXXX.png frames but the "
            f"clip has {frame_count}; render the layer for the same frame count"
        )
    missing = sorted(set(range(frame_count)) - set(indexed))
    if missing:
        raise RuntimeError(
            f"agent layer {directory} is missing zero-based frame indices {missing[:8]} "
            f"({len(missing)} in total); the layer must be agent_0000.png .. "
            f"agent_{frame_count - 1:04d}.png"
        )
    frames = [indexed[index] for index in range(frame_count)]

    for path in frames:
        with Image.open(path) as image:
            mode, size = image.mode, image.size
        if mode != "RGBA":
            raise RuntimeError(
                f"agent layer frame {path.name} is mode {mode}, not RGBA; the layer must "
                "carry an alpha channel or there is nothing to composite over the plate"
            )
        if size != (resolution, resolution):
            raise RuntimeError(
                f"agent layer frame {path.name} is {size[0]}x{size[1]} but the plate is "
                f"{resolution}x{resolution}; refusing to resize, because a rescaled layer "
                "puts the vehicle in the wrong maze cell and that changes the answer"
            )

    sidecar: dict[str, Any] | None = None
    sidecar_path = directory / AGENT_LAYER_SIDECAR
    if sidecar_path.exists():
        sidecar = json.loads(sidecar_path.read_text())
        disagreements: list[str] = []
        if "frame_count" in sidecar and int(sidecar["frame_count"]) != frame_count:
            disagreements.append(f"frame_count {sidecar['frame_count']} != {frame_count}")
        if "fps" in sidecar and int(sidecar["fps"]) != fps:
            disagreements.append(f"fps {sidecar['fps']} != {fps}")
        if "resolution" in sidecar:
            pair = resolution_pair(sidecar["resolution"])
            if pair != (resolution, resolution):
                disagreements.append(f"resolution {pair} != ({resolution}, {resolution})")
        if "ortho_scale" in sidecar and not math.isclose(
            float(sidecar["ortho_scale"]), ortho_scale, rel_tol=0.0, abs_tol=ORTHO_SCALE_TOLERANCE
        ):
            disagreements.append(f"ortho_scale {sidecar['ortho_scale']} != {ortho_scale}")
        # Identity, not just shape. Every O-39 corn_maze sample renders 96 frames at
        # 1024 square, 16 fps, ortho_scale 11.2, so the four checks above accept a layer
        # rendered for a DIFFERENT sample or family without complaint -- which is exactly
        # the failure the error message claims to catch. These fields do discriminate.
        merged = dict(sidecar.get("source") or {})
        merged.update({key: value for key, value in sidecar.items() if key != "source"})
        for key, expected in identity.items():
            if key not in merged:
                continue
            found = merged[key]
            if isinstance(expected, (list, tuple)):
                found = list(found) if isinstance(found, (list, tuple)) else found
                expected = list(expected)
            if found != expected:
                disagreements.append(f"{key} {found!r} != {expected!r}")
        if disagreements:
            raise RuntimeError(
                f"{sidecar_path} disagrees with the render manifest: "
                + "; ".join(disagreements)
                + ". The layer was rendered for a different clip than this plate."
            )

    return AgentLayer(directory=directory, frames=frames, resolution=resolution, sidecar=sidecar)


def solve_path(
    grid: np.ndarray, start: tuple[int, int], end: tuple[int, int]
) -> list[tuple[int, int]]:
    """Find the route the agent takes through the maze.

    Args:
        grid: ``(N, N)`` array where 1 is open and 0 is wall.
        start: Start cell.
        end: Goal cell.

    Returns:
        Cells from start to goal inclusive.

    Raises:
        RuntimeError: If the goal is unreachable.
    """
    size = grid.shape[0]
    previous: dict[tuple[int, int], Any] = {start: None}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        if current == end:
            break
        row, col = current
        for drow, dcol in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (row + drow, col + dcol)
            if 0 <= nxt[0] < size and 0 <= nxt[1] < size and grid[nxt] == 1 and nxt not in previous:
                previous[nxt] = current
                queue.append(nxt)
    if end not in previous:
        raise RuntimeError("maze has no solution; the grid or endpoints are wrong")
    path: list[tuple[int, int]] = []
    node: Any = end
    while node is not None:
        path.append(node)
        node = previous[node]
    return path[::-1]


def build_timeline(path_length: int, frame_count: int, fps: int) -> list[int]:
    """Reproduce the renderer's frame-to-path-index schedule.

    Args:
        path_length: Number of cells in the route.
        frame_count: Frames in the clip.
        fps: Frames per second.

    Returns:
        One path index per frame; -1 means the agent is still holding on the start cell.
    """
    initial = int(fps * INITIAL_HOLD_SECONDS)
    final = int(fps * FINAL_HOLD_SECONDS)
    available = TIMELINE_BUDGET_FRAMES - initial - final
    per_step = max(1, available // path_length)
    if initial + per_step * path_length + final > TIMELINE_BUDGET_FRAMES:
        per_step = 1
        remaining = TIMELINE_BUDGET_FRAMES - path_length
        initial = max(1, int(remaining * 0.4))
        final = max(1, remaining - initial)
    timeline = [-1] * initial
    for index in range(path_length):
        timeline.extend([index] * per_step)
    timeline.extend([path_length - 1] * final)
    return (timeline + [path_length - 1] * frame_count)[:frame_count]


def amber_mask(frame: np.ndarray) -> np.ndarray:
    """Mask the lit amber lamps an editor may have added.

    Args:
        frame: ``(H, W, 3)`` uint8 RGB.

    Returns:
        Boolean mask of lamp pixels.
    """
    red, green, blue = (frame[..., i].astype(float) for i in range(3))
    return (red > 150) & (green > 90) & (green < 215) & (blue < 115) & (red > blue * 1.8)


def opened(mask: np.ndarray) -> np.ndarray:
    """Erode then dilate a mask by one pixel, dropping isolated speckle.

    The vehicle mask keys on "red or very dark", and tilled earth is full of 1-3 px dark
    clods while shadowed corn is dark throughout. Without this, an 8-connected component
    starting on the tractor bridges through that speckle into the corn and its bounding box
    grows by half a cell -- measured: 43x30 px opened against 54x48 raw on this plate.

    Args:
        mask: Boolean mask.

    Returns:
        The opened mask, same shape.
    """
    height, width = mask.shape

    def sweep(source: np.ndarray, combine: Any, fill: bool) -> np.ndarray:
        padded = np.pad(source, 1, mode="constant", constant_values=fill)
        return combine([padded[a : a + height, b : b + width] for a in range(3) for b in range(3)])

    return sweep(sweep(mask, np.minimum.reduce, True), np.maximum.reduce, False)


def vehicle_box(
    plate: np.ndarray, geometry: Geometry, start_cell: tuple[int, int]
) -> tuple[tuple[int, int, int, int], np.ndarray] | None:
    """Find the editor's parked vehicle around the route's start cell.

    Keys on "red-dominant or very dark, and not green": the quad is a red body on dark
    wheels, while the start marker it overlaps is green and must SURVIVE -- the agent layer
    renders the vehicle, its shadow and its ruts, and nothing else, so a marker healed away
    here is gone from the clip for good.

    Args:
        plate: ``(H, W, 3)`` uint8 RGB.
        geometry: Cell-to-pixel mapping for this clip.
        start_cell: Route start cell, where the vehicle is parked.

    Returns:
        The vehicle's box as ``(y0, y1, x0, x1)`` and a full-frame boolean mask of the
        component it came from, or None if no red body was found. The mask is the vehicle's
        SILHOUETTE, and sprite mode needs it: deriving the sprite's alpha from colour
        distance to its own border instead carries a rectangle of the start cell's earth
        along with the vehicle, visible as a pale patch sliding down the corridor.
    """
    resolution = plate.shape[0]
    centre_x, centre_y = geometry.cell_to_pixel(*start_cell)
    reach = geometry.cell_px * 1.1
    y0, y1 = max(0, int(centre_y - reach)), min(resolution, int(centre_y + reach))
    x0, x1 = max(0, int(centre_x - reach)), min(resolution, int(centre_x + reach))
    window = plate[y0:y1, x0:x1].astype(float)
    red, green, blue = (window[..., i] for i in range(3))
    red_body = (red > 100) & (red > green * 1.45) & (red > blue * 1.45)
    mask = (red_body | (window.max(axis=-1) < 78)) & ~((green > red * 1.05) & (green > 60))
    cleaned = opened(mask)

    best: tuple[int, tuple[int, int, int, int]] | None = None
    for box in blob_boxes(cleaned, min_pixels=40):
        # The component that owns the red paint is the vehicle; dark corn shadow has none.
        score = int(red_body[box[0] : box[1], box[2] : box[3]].sum())
        if score and (best is None or score > best[0]):
            best = (score, box)
    if best is None:
        return None
    by0, by1, bx0, bx1 = best[1]
    silhouette = np.zeros((resolution, resolution), dtype=bool)
    silhouette[y0 + by0 : y0 + by1, x0 + bx0 : x0 + bx1] = cleaned[by0:by1, bx0:bx1]
    return (by0 + y0, by1 + y0, bx0 + x0, bx1 + x0), silhouette


def start_marker_box(
    plate: np.ndarray, geometry: Geometry, start_cell: tuple[int, int]
) -> tuple[int, int, int, int] | None:
    """Find the green start-marker plate the vehicle is parked on.

    The vehicle overlaps it, so a box tight enough to remove the vehicle still clips the
    marker's top edge and leaves a disc with a flat side. The agent layer renders the
    vehicle, its shadow and its ruts and nothing else, so whatever is healed here is gone
    from the clip: the marker has to be put back byte for byte.

    Args:
        plate: ``(H, W, 3)`` uint8 RGB.
        geometry: Cell-to-pixel mapping for this clip.
        start_cell: Route start cell, which the marker is centred on.

    Returns:
        The marker's box as ``(y0, y1, x0, x1)``, or None if no green disc was found.
    """
    resolution = plate.shape[0]
    centre_x, centre_y = geometry.cell_to_pixel(*start_cell)
    reach = geometry.cell_px * 0.9
    y0, y1 = max(0, int(centre_y - reach)), min(resolution, int(centre_y + reach))
    x0, x1 = max(0, int(centre_x - reach)), min(resolution, int(centre_x + reach))
    window = plate[y0:y1, x0:x1].astype(float)
    red, green, blue = (window[..., i] for i in range(3))
    mask = (green > red * 1.25) & (green > 90) & (blue < green * 0.9)
    boxes = blob_boxes(mask, min_pixels=40)
    if not boxes:
        return None
    by0, by1, bx0, bx1 = max(boxes, key=lambda b: (b[1] - b[0]) * (b[3] - b[2]))
    return by0 + y0, by1 + y0, bx0 + x0, bx1 + x0


def corridor_donor(
    grid: np.ndarray,
    geometry: Geometry,
    path: list[tuple[int, int]],
    box: tuple[int, int, int, int],
) -> tuple[int, int] | None:
    """Pick a patch of clean corridor to repair the vehicle's hole with.

    The generic donor search scores candidate patches by median colour at fixed offsets,
    which on this plate reached past a one-cell-wide corridor and pasted a corn plant into
    it -- an obstacle in an open corridor, which changes the maze, not just the look. The
    route itself is a list of cells the grid guarantees are open, so use it: walk forward
    along the path until a shifted copy of the box clears the original and covers open
    cells only.

    Args:
        grid: ``(N, N)`` array where 1 is open and 0 is wall.
        geometry: Cell-to-pixel mapping for this clip.
        path: Route cells from start to goal.
        box: The hole to fill, as ``(y0, y1, x0, x1)``.

    Returns:
        A ``(dy, dx)`` pixel offset to copy from, or None if the route offers none.
    """
    y0, y1, x0, x1 = box
    origin_x, origin_y = geometry.cell_to_pixel(*path[0])
    size = grid.shape[0]
    for cell in path[1:]:
        target_x, target_y = geometry.cell_to_pixel(*cell)
        dy, dx = int(round(target_y - origin_y)), int(round(target_x - origin_x))
        if abs(dy) < y1 - y0 and abs(dx) < x1 - x0:
            continue  # still overlaps the hole, so it would copy the vehicle back in
        top, bottom, left, right = y0 + dy, y1 + dy, x0 + dx, x1 + dx
        if top < 0 or left < 0 or bottom > geometry.resolution or right > geometry.resolution:
            continue
        rows = {
            geometry.pixel_to_cell(x, y)[0] for y in (top, bottom - 1) for x in (left, right - 1)
        }
        cols = {
            geometry.pixel_to_cell(x, y)[1] for y in (top, bottom - 1) for x in (left, right - 1)
        }
        cells = [(r, c) for r in rows for c in cols]
        if all(0 <= r < size and 0 <= c < size and grid[r, c] == 1 for r, c in cells):
            return dy, dx
    return None


def blob_boxes(mask: np.ndarray, min_pixels: int = 6) -> list[tuple[int, int, int, int]]:
    """Group a mask into connected-component bounding boxes.

    Args:
        mask: Boolean mask.
        min_pixels: Discard components smaller than this.

    Returns:
        Boxes as ``(y0, y1, x0, x1)``.
    """
    height, width = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    boxes: list[tuple[int, int, int, int]] = []
    for sy in range(height):
        for sx in range(width):
            if not mask[sy, sx] or seen[sy, sx]:
                continue
            queue = deque([(sy, sx)])
            seen[sy, sx] = True
            points = []
            while queue:
                cy, cx = queue.popleft()
                points.append((cy, cx))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = cy + dy, cx + dx
                        if (
                            0 <= ny < height
                            and 0 <= nx < width
                            and mask[ny, nx]
                            and not seen[ny, nx]
                        ):
                            seen[ny, nx] = True
                            queue.append((ny, nx))
            if len(points) < min_pixels:
                continue
            ys = [p[0] for p in points]
            xs = [p[1] for p in points]
            boxes.append((min(ys), max(ys) + 1, min(xs), max(xs) + 1))
    return boxes


def heal(
    frame: np.ndarray,
    box: tuple[int, int, int, int],
    pad: int = 4,
    donor: tuple[int, int] | None = None,
) -> None:
    """Paint over a region by copying nearby ground, preserving its grain.

    A flat median fill reads as a blot -- measured: removing the agent left an obvious
    brown rectangle on tilled earth. Copying a real patch of neighbouring ground keeps the
    ruts and clods, so the repair disappears into the field.

    When ``donor`` is given the search is skipped and that offset is used. The unguided
    search only knows colour, and on a maze it will happily reach across a one-cell
    corridor into the crop -- measured: it pasted a corn plant into the corridor the agent
    has to drive down. Callers that know which patches are open ground should say so.

    Args:
        frame: ``(H, W, 3)`` uint8 RGB, modified in place.
        box: Region to remove as ``(y0, y1, x0, x1)``.
        pad: Width of the surrounding ring used to score donor candidates.
        donor: Explicit ``(dy, dx)`` pixel offset to copy the repair from.
    """
    y0, y1, x0, x1 = box
    height, width, _ = frame.shape
    box_h, box_w = y1 - y0, x1 - x0
    if box_h <= 0 or box_w <= 0:
        return
    ring = frame[
        max(0, y0 - pad) : min(height, y1 + pad), max(0, x0 - pad) : min(width, x1 + pad)
    ].reshape(-1, 3)
    if ring.size == 0:
        return
    target = np.median(ring, axis=0)

    best_patch = None
    best_score = None
    if donor is not None:
        sy, sx = y0 + donor[0], x0 + donor[1]
        if 0 <= sy and 0 <= sx and sy + box_h <= height and sx + box_w <= width:
            best_patch = frame[sy : sy + box_h, sx : sx + box_w].copy()
    else:
        for distance in (1.6, 2.4, 3.2):
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1)):
                sy = int(y0 + dy * distance * box_h)
                sx = int(x0 + dx * distance * box_w)
                if sy < 0 or sx < 0 or sy + box_h > height or sx + box_w > width:
                    continue
                candidate = frame[sy : sy + box_h, sx : sx + box_w]
                score = float(np.linalg.norm(np.median(candidate.reshape(-1, 3), axis=0) - target))
                if best_score is None or score < best_score:
                    best_score, best_patch = score, candidate.copy()
    if best_patch is None:
        frame[y0:y1, x0:x1] = target.astype(np.uint8)
        return
    # Feather the seam so the donor patch does not print a visible rectangle either. Keep
    # it NARROW: at 22% of the box a 38 px hole feathered over 8 px, and everything the box
    # was meant to remove survived at partial opacity within that ring -- the tractor's red
    # fender arcs were still legible after the heal. The caller pads the box by more than
    # this, so the whole blend lands on clean ground.
    yy, xx = np.mgrid[0:box_h, 0:box_w]
    edge = np.minimum.reduce([yy, xx, box_h - 1 - yy, box_w - 1 - xx]).astype(float)
    blend = np.clip(edge / max(1.0, min(4.0, min(box_h, box_w) * 0.22)), 0, 1)[..., None]
    frame[y0:y1, x0:x1] = (
        best_patch.astype(float) * blend + frame[y0:y1, x0:x1].astype(float) * (1 - blend)
    ).astype(np.uint8)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edited-frame", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offset", default="0,0", help="Sub-frame dx,dy fitted to the edit.")
    parser.add_argument(
        "--agent-layer",
        type=Path,
        default=None,
        help="Directory of rendered agent_XXXX.png RGBA frames (vehicle, its cast shadow and "
        "the tyre ruts, over transparency). When given, the moving object is composited from "
        "Blender instead of from a sprite lifted out of the plate.",
    )
    parser.add_argument(
        "--keep-editor-lamps",
        action="store_true",
        help="Leave the editor's lamps burning instead of re-lighting on the true schedule. "
        "Leaks the route; for comparison only.",
    )
    return parser.parse_args()


def main() -> None:
    """Compose the clip."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    metadata = json.loads(args.metadata.read_text())
    manifest = json.loads(args.manifest.read_text())
    parameters = metadata["parameters"]
    verification = manifest["verification"]
    renderer = manifest["renderer"]

    grid = np.array(parameters["grid"])
    size = int(parameters["grid_size"])
    objects = {
        o["symbol"]: tuple(o["position"]) for o in parameters["objects"] if o.get("position")
    }
    path = solve_path(grid, objects["start"], tuple(verification["computed_final_cell"]))
    if len(path) != int(verification["path_length"]):
        raise RuntimeError(
            f"recovered a {len(path)}-cell route but the manifest records "
            f"{verification['path_length']}; the route is not the one that was rendered"
        )
    # Prefer the route the generator actually recorded, and when both exist require them to
    # agree CELL BY CELL, not merely in length. render_agent_layer.py drives the vehicle
    # from these stored positions while this file re-derives its own by BFS; on a maze with
    # two distinct shortest routes both pass a length check, and the clip would then light
    # lamps along one route while the rendered vehicle and its ruts follow the other.
    recorded = next(
        (
            [tuple(point) for point in item["positions"]]
            for item in parameters["objects"]
            if item.get("symbol") == "path" and item.get("positions")
        ),
        None,
    )
    if recorded is not None:
        if len(recorded) == len(path) and recorded != path:
            raise RuntimeError(
                "the BFS route and the generator's recorded route are both "
                f"{len(path)} cells but diverge at index "
                f"{next(i for i, (a, b) in enumerate(zip(path, recorded)) if a != b)}; "
                "the lamps and the rendered vehicle would follow different routes"
            )
        path = recorded
    logger.info("route: %d cells, start %s -> goal %s", len(path), path[0], path[-1])

    frame_count = int(renderer["frame_count"])
    fps = int(renderer["fps"])
    timeline = build_timeline(len(path), frame_count, fps)
    resolution = int(renderer["resolution"][0])
    dx, dy = (float(v) for v in args.offset.split(","))
    ortho_scale = float(renderer["ortho_scale"])
    geometry = Geometry(size, resolution, ortho_scale, (dx, dy))

    # Validate the layer before any pixel work: a mismatched layer is an answer-affecting
    # defect, and there is no reason to spend a heal pass discovering it.
    agent_layer: AgentLayer | None = None
    if args.agent_layer is not None:
        agent_layer = load_agent_layer(
            args.agent_layer,
            frame_count=frame_count,
            resolution=resolution,
            fps=fps,
            ortho_scale=ortho_scale,
            identity={
                key: manifest[key]
                for key in ("family", "variant_id", "sample_index", "source_metadata_sha256")
                if key in manifest
            }
            | {
                key: verification[key]
                for key in ("grid_sha256", "grid_size", "path_length", "computed_final_cell")
                if key in verification
            },
        )
        # The layer is rendered in render space; the lamps are drawn through --offset. Both
        # have to move together or the vehicle drives beside its own trail.
        agent_layer.offset_px = (dx * resolution, dy * resolution)
        logger.info("agent layer accepted: %s", json.dumps(agent_layer.to_dict()))
    else:
        logger.info("no --agent-layer given; falling back to the sprite lifted from the plate")

    plate = np.asarray(
        Image.open(args.edited_frame).convert("RGB").resize((resolution, resolution), Image.LANCZOS)
    ).copy()

    lamp_sprite = None
    if not args.keep_editor_lamps:
        scale = (resolution / 1024.0) ** 2
        boxes = blob_boxes(amber_mask(plate), min_pixels=max(6, int(LAMP_MIN_PIXELS * scale)))
        logger.info(
            "editor lamps found: %d — masking and re-lighting on the true schedule", len(boxes)
        )
        if boxes:
            # Keep one as the sprite so the re-lit lamps still look photographed.
            by0, by1, bx0, bx1 = max(boxes, key=lambda b: (b[1] - b[0]) * (b[3] - b[2]))
            pad = 3
            lamp_sprite = plate[max(0, by0 - pad) : by1 + pad, max(0, bx0 - pad) : bx1 + pad].copy()
        for box in boxes:
            heal(plate, box)

    # Lift the agent off the plate so it can be moved, and heal the hole it leaves.
    #
    # Both halves of this were wrong before and both were caught by looking at the crop.
    # The box was centred on the largest RED blob and grown to a fixed 0.8 cell: the red
    # mask sees only the painted body, so the box missed the dark wheels and cab and left
    # 46% of the tractor on the plate -- which in layer mode rides along as a second,
    # stationary vehicle for all 96 frames. Growing it to a whole cell instead swallowed
    # the green start marker, which the agent layer does NOT re-render, and the colour-only
    # donor search then reached across the one-cell corridor and pasted a corn plant into
    # it. So: find the vehicle by its own colours, keep the box tight, and take the repair
    # from a cell the grid proves is open corridor.
    cell_px = geometry.cell_px
    start_px, start_py = geometry.cell_to_pixel(*path[0])
    found = vehicle_box(plate, geometry, path[0])
    silhouette = None
    if found is None:
        if agent_layer is None:
            raise RuntimeError(
                "no vehicle found near the start cell, and without --agent-layer the "
                "sprite has to be lifted from it"
            )
        logger.warning("no vehicle found near the start cell; the plate is left untouched")
        ay0, ay1, ax0, ax1 = 0, 0, 0, 0
    else:
        (ay0, ay1, ax0, ax1), silhouette = found
    # Margin: the mask stops at the paint, but the antialiased rim and the vehicle's own
    # drop shadow bleed past it, and heal() feathers its seam inwards. Both have to fit
    # inside this ring or the thing being removed shows through the blend.
    margin = max(6, int(cell_px * 0.16))
    ay0, ay1 = max(0, ay0 - margin), min(resolution, ay1 + margin)
    ax0, ax1 = max(0, ax0 - margin), min(resolution, ax1 + margin)
    agent = plate[ay0:ay1, ax0:ax1].copy()
    agent_h, agent_w, _ = agent.shape
    donor = corridor_donor(grid, geometry, path, (ay0, ay1, ax0, ax1))
    if donor is None:
        logger.warning(
            "no open-corridor donor fits the %dx%d hole; falling back to the colour search, "
            "which can reach into the crop",
            agent_w,
            agent_h,
        )
    marker = start_marker_box(plate, geometry, path[0])
    keep = None if marker is None else plate[marker[0] : marker[1], marker[2] : marker[3]].copy()
    heal(plate, (ay0, ay1, ax0, ax1), pad=8, donor=donor)
    if keep is not None and marker is not None:
        plate[marker[0] : marker[1], marker[2] : marker[3]] = keep
        logger.info("start marker restored: x[%d,%d] y[%d,%d]", marker[2], marker[3], *marker[:2])
    logger.info(
        "agent %dx%d lifted from (%d,%d), start cell %s at (%.1f,%.1f), hole healed",
        agent_w,
        agent_h,
        ax0,
        ay0,
        path[0],
        start_px,
        start_py,
    )

    # Who draws the vehicle's BODY. Blender can, but on this family it should not: the
    # agent build_o39 makes is a bevelled red box on four flat discs, faintly emissive,
    # with metallic wheels that mirror an overcast sky -- rendered faithfully and dropped
    # onto a photoreal field it reads as a pale toy, measurably worse than the tractor the
    # image editor painted. So the layer is rendered with --hide-vehicle: Blender casts the
    # shadow and cuts the ruts, which a sprite can never do, and the plate keeps supplying
    # the vehicle's appearance. Rotating that sprite is exact rather than approximate here,
    # because the camera is orthographic and pointing straight down, so an in-plane
    # rotation is precisely what a vehicle turning underneath it does.
    layer_has_body = (
        bool((agent_layer.sidecar or {}).get("vehicle_visible", True)) if agent_layer else False
    )
    if agent_layer is not None:
        logger.info(
            "vehicle body from: %s", "the Blender layer" if layer_has_body else "the plate's sprite"
        )
    if not layer_has_body:
        # The sprite's alpha is the SILHOUETTE the vehicle was found by, not a colour
        # distance to the sprite box's own border. The distance version scored every pixel
        # against the median of the box's edge ring and kept anything more than 34 away --
        # but tilled earth varies by more than 34 all by itself, so a rectangle of the
        # start cell's soil was kept along with the vehicle and slid down the corridor with
        # it as a pale patch. The silhouette already excludes the ground by construction:
        # it is exactly the red-or-dark, not-green component that identified the vehicle.
        if silhouette is not None:
            alpha = silhouette[ay0:ay1, ax0:ax1].astype(float)
        else:
            ring = np.concatenate(
                [
                    agent[:3].reshape(-1, 3),
                    agent[-3:].reshape(-1, 3),
                    agent[:, :3].reshape(-1, 3),
                    agent[:, -3:].reshape(-1, 3),
                ]
            )
            ground = np.median(ring, axis=0)
            difference = np.linalg.norm(agent.astype(float) - ground, axis=-1)
            alpha = np.clip((difference - 34.0) / 22.0, 0.0, 1.0)
        # Close single-pixel holes so wheels and body read as one object.
        padded = np.pad(alpha, 1, mode="constant")
        alpha = np.maximum.reduce(
            [padded[a : a + agent_h, b : b + agent_w] for a in range(3) for b in range(3)]
        )
        # One pixel of softness on the edge. A binary silhouette rotated by 90 degrees
        # aliases into a staircase; a 3x3 mean is enough to kill that without feathering
        # the vehicle back into a blob, which is the failure the radial version had.
        padded = np.pad(alpha, 1, mode="edge")
        alpha = (
            sum(padded[a : a + agent_h, b : b + agent_w] for a in range(3) for b in range(3)) / 9.0
        )
        # Cut the start marker out of the sprite. The vehicle is parked overlapping it, so
        # a box tight enough to catch the wheels also clips the top of the green plate --
        # and that slice then RIDES ALONG, a green crescent stuck to the tractor in all 96
        # frames, while the marker it was cut from also stays put on the start cell.
        if marker is not None:
            pad_px = 2
            top = max(0, marker[0] - pad_px - ay0)
            bottom = min(agent_h, marker[1] + pad_px - ay0)
            left = max(0, marker[2] - pad_px - ax0)
            right = min(agent_w, marker[3] + pad_px - ax0)
            if bottom > top and right > left:
                alpha[top:bottom, left:right] = 0.0
                logger.info(
                    "start marker cut out of the sprite: %dx%d px", right - left, bottom - top
                )
        sprite = Image.fromarray(
            np.dstack([agent, (alpha * 255).astype(np.uint8)]).astype(np.uint8), mode="RGBA"
        )
        # The vehicle in the source frame points along +x, so heading is measured from east.
        base_heading = 0.0

        # When a layer is present its sidecar carries the heading the SHADOW and the RUTS
        # were rendered at. Re-deriving the sprite's heading here would be a second
        # implementation of the same convention, and the two only have to disagree by a
        # sign for the vehicle to face across its own tracks.
        layer_headings: list[float] = []
        if agent_layer is not None and agent_layer.sidecar:
            layer_headings = [float(value) for value in agent_layer.sidecar.get("headings", [])]
            if layer_headings and len(layer_headings) != frame_count:
                raise RuntimeError(
                    f"the layer records {len(layer_headings)} headings for a {frame_count}-frame "
                    "clip; the sprite and the rendered shadow would not agree"
                )
        if layer_headings:
            logger.info("sprite headings taken from the layer's sidecar")

        def placed(
            row_a: tuple[float, float], row_b: tuple[float, float], frame_index: int
        ) -> tuple[Image.Image, float]:
            """Rotate the sprite to face the direction of travel.

            Args:
                row_a: Cell being left, as (row, col).
                row_b: Cell being entered.
                frame_index: Zero-based clip frame, used to look up the layer's heading.

            Returns:
                The rotated RGBA sprite and its heading in degrees.
            """
            if layer_headings:
                # The renderer measures heading in radians from +X, counter-clockwise in
                # world space. Image y grows downward, which is the same flip the branch
                # below applies, so the degree value carries across unchanged.
                heading = math.degrees(layer_headings[frame_index])
            else:
                drow = row_b[0] - row_a[0]
                dcol = row_b[1] - row_a[1]
                if drow == 0 and dcol == 0:
                    heading = base_heading
                else:
                    # Image y grows downward, so a positive row delta is a downward heading.
                    heading = math.degrees(math.atan2(-drow, dcol))
            rotated = sprite.rotate(heading - base_heading, resample=Image.BICUBIC, expand=True)
            return rotated, heading

        def paste(
            canvas_img: Image.Image, spr: Image.Image, px: float, py: float, opacity: float = 1.0
        ) -> None:
            """Composite a sprite centred on a pixel position.

            Args:
                canvas_img: Target image, modified in place.
                spr: RGBA sprite.
                px: Centre x.
                py: Centre y.
                opacity: Global multiplier on the sprite's alpha.
            """
            if opacity < 1.0:
                bands = list(spr.split())
                bands[3] = bands[3].point(lambda v: int(v * opacity))
                spr = Image.merge("RGBA", bands)
            canvas_img.paste(spr, (int(px - spr.width / 2), int(py - spr.height / 2)), spr)

        # A soft dark ellipse under the vehicle: without contact shadow a composited object
        # reads as a sticker lying on the image rather than an object on the ground. It is a
        # stand-in, and it is dropped the moment a layer supplies the real one -- stacking a
        # fake ellipse under a ray-traced shadow would double the contact darkening.
        shadow = None
        if agent_layer is None:
            shadow_size = int(max(agent_w, agent_h) * 1.15)
            shadow = Image.new("RGBA", (shadow_size, shadow_size), (0, 0, 0, 0))
            yy, xx = np.mgrid[0:shadow_size, 0:shadow_size]
            centre = (shadow_size - 1) / 2
            radial = np.sqrt(((yy - centre) / centre) ** 2 + ((xx - centre) / centre) ** 2)
            shadow_alpha = np.clip(1.0 - radial, 0, 1) ** 1.6 * 110
            shadow.putalpha(Image.fromarray(shadow_alpha.astype(np.uint8)))

    temp = Path(tempfile.mkdtemp(prefix="natural-clip-"))
    try:
        for frame_index in range(frame_count):
            canvas = plate.copy()
            index = timeline[frame_index]
            if lamp_sprite is not None and index >= 0:
                lh, lw, _ = lamp_sprite.shape
                for lit in range(index + 1):
                    row, col = path[lit]
                    px, py = geometry.cell_to_pixel(row, col)
                    y0 = int(py - lh / 2)
                    x0 = int(px - lw / 2)
                    if 0 <= y0 < resolution - lh and 0 <= x0 < resolution - lw:
                        canvas[y0 : y0 + lh, x0 : x0 + lw] = lamp_sprite
            frame_image = Image.fromarray(canvas).convert("RGBA")
            if agent_layer is not None:
                # The renderer writes STRAIGHT (un-premultiplied) alpha on purpose, so a
                # plain alpha-over is the correct composite and the ONLY correct one here.
                # Do not "fix" this by dividing the colour through by alpha: that would
                # un-premultiply pixels that were never premultiplied and halo the vehicle.
                # This goes down BEFORE the sprite, so the shadow and ruts sit under it.
                frame_image = Image.alpha_composite(frame_image, agent_layer.frame(frame_index))
            if not layer_has_body:
                # Sub-frame sampling reproduces the renderer's motion blur (shutter 0.5). The
                # agent crosses a full cell per frame, so without it the vehicle teleports.
                index_now = max(0, index)
                index_next = min(index_now + 1, len(path) - 1)
                samples = MOTION_BLUR_SAMPLES if index >= 0 and index_now != index_next else 1
                for sample in range(samples):
                    frac = (sample / samples) * SHUTTER if samples > 1 else 0.0
                    row = path[index_now][0] * (1 - frac) + path[index_next][0] * frac
                    col = path[index_now][1] * (1 - frac) + path[index_next][1] * frac
                    px, py = geometry.cell_to_pixel(row, col)
                    rotated, _ = placed(path[index_now], path[index_next], frame_index)
                    if shadow is not None:
                        paste(frame_image, shadow, px + 1.5, py + 2.0, 1.0 / samples)
                    paste(frame_image, rotated, px, py, 1.0 / samples)
            canvas = np.asarray(frame_image.convert("RGB")).copy()
            Image.fromarray(canvas).save(temp / f"{frame_index:04d}.png")

        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError("ffmpeg was not found")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(temp / "%04d.png"),
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(args.output),
            ],
            check=True,
        )
        logger.info(
            "wrote %s (%d frames @ %d fps, %s agent)",
            args.output,
            frame_count,
            fps,
            "rendered-layer" if agent_layer is not None else "lifted-sprite",
        )
    finally:
        shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    main()
