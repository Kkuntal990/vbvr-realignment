#!/usr/bin/env python3
"""Locate the agent in a natural-domain clip by colour, as a fallback for point tracking.

``gate_trajectory.py`` anchors on CoTracker3.  Measured 2026-08-21 on the v7 Cycles
renders that instrument reads ``tracked_travel_frac = 0.00`` on all twenty O-39 clips: it
latches onto the static green start marker and never follows the agent, which is a smooth
low-texture vehicle on cluttered ground.  G-12 is marginal at 15/20, O-15 fine at 19/20.
Direct frame inspection confirmed the renders are correct, so the tracker is the problem
and a second, independent instrument is the fix.

**The premise this module was commissioned under is only true for one of the three motion
families, and the correction is the whole design.**  ``metadata.json`` does carry
``parameters.objects`` with a per-object ``color``, but the Blender renderer only paints
the agent from that field in **O-15** (``build_o15`` reads ``objects[0]["color"]``).  In
**G-12** the agent is ``make_robot(variant)`` and in **O-39** it is a hardcoded vehicle;
both take a fixed *theme* colour and the metadata colours describe the rewards, not the
mover.  Worse, and this is the measured failure's actual mechanism:

============  ==========================================  ==============================
O-39 variant  agent parts                                 collides with
============  ==========================================  ==============================
5 "vehicle"   ``field_quad`` / body, red ``(215, 38, 38)`` goal marker, byte-identical
5 "robot"     beacon, green ``(35, 190, 65)``              **start marker**, byte-identical
============  ==========================================  ==============================

Every O-39 variant's agent shares an exact RGB with a static marker, and in five of them
that marker is the very green disc CoTracker sat on.  **Colour thresholding alone cannot
separate them, so it is not offered as an option here.**  What separates them is that one
of the two moves: a pixel that matches the target colour in nearly every frame is scenery.
That temporal rejection is on by default and is the part that makes O-39 measurable.

It also gives the honest failure mode for free.  If the agent never moves, static
rejection deletes it too and the clip reports zero confidence -- unmeasured, not passed.
That is the correct answer for a gate whose whole job is to notice that nothing moved.

The detector reports a per-frame confidence and **never** invents a centroid: a frame with
no matching pixels gets ``NaN`` and confidence ``0.0``.  The caller decides.  See
``AgentTrack.is_measured`` for the recommended bar.

Example::

    python scripts/themes/detect_agent.py \\
        --clip /outputs/theme-smoke/v7-video/O-39/00/variants/hedge_maze
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------------------
# Thresholds.  Every default here is a fraction or a pixel count, never a hardcoded frame
# size, so the same numbers hold at 512 and at 1024.
# --------------------------------------------------------------------------------------

# Hue is the quantity that survives restaging -- a rendered pixel is albedo x irradiance,
# so it is legitimately brighter and less saturated than the material colour.  The same
# reasoning is spelled out at length in verify_variant_renders.py, which measured O-17
# mixture hues drifting up to 26.4 degrees under transmissive staging.  These renders also
# go through the AgX view transform, which desaturates saturated colour on the way out, so
# the saturation and value gates are deliberately loose and the hue gate carries the work.
DEFAULT_HUE_TOLERANCE_DEG = 20.0
DEFAULT_SAT_TOLERANCE = 0.42
DEFAULT_VAL_TOLERANCE = 0.50

# Below these the target is grey, near-black or near-white and its hue is numerical noise.
# G-12's agents are routinely dark (35, 42, 48) or silver (150, 165, 172), so this branch
# is not an edge case here -- it is half the corpus.  Those targets are matched on plain
# RGB distance instead.
ACHROMATIC_SATURATION = 0.20
ACHROMATIC_VALUE = 0.20
DEFAULT_RGB_TOLERANCE = 52.0

# A component smaller than this is noise, not an agent.  A component at least this large is
# eligible for full confidence.  At the 1024px renders an O-39 vehicle is ~45x28 px and a
# G-12 beacon lamp ~14 px across, so the floor has to stay low.
DEFAULT_MIN_AREA_PX = 12
DEFAULT_CONFIDENT_AREA_PX = 60

# A pixel matching the target colour in at least this fraction of frames is scenery.  The
# agent occupies any given pixel for only a few frames of its traverse, so the gap between
# the two populations is wide and the exact cut is not delicate.
DEFAULT_STATIC_FRACTION = 0.90

# Refuse to label a mask larger than this rather than spending minutes on it.  A legitimate
# agent blob is a few thousand pixels; a mask of this size means the tolerances are wrong,
# which is a finding to report, not a cost to absorb.
DEFAULT_MAX_MASK_PIXELS = 150_000

# Recommended bars for "this frame located the agent" and "this clip is measurable at all".
# Exported so the gate and the CLI cannot drift apart.
CONFIDENT_FRAME = 0.25
MIN_MEASURED_FRACTION = 0.60

# Mirrors gate_trajectory.DEFAULT_TRACK_MAX_SIDE so the adapter is a literal drop-in.
# Colour detection is O(pixels) on the CPU and does not need CoTracker's VRAM-driven
# downscale, so 0 (full resolution) is this module's own default.
DEFAULT_TRACK_MAX_SIDE = 512


# --------------------------------------------------------------------------------------
# What colour the agent actually is.
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PaletteEntry:
    """One painted part of an agent, transcribed from the renderer.

    Attributes:
        rgb: Material base colour as authored, 0-255.  The *rendered* pixel is this times
            irradiance and then through AgX, so it is matched with tolerance, never
            exactly.
        part: The Blender object name, so a reader can find it in the renderer.
        collides_with: Name of a static scene element painted the same colour, empty when
            the part is unique.  A non-empty value here is why static rejection is
            mandatory rather than optional.
    """

    rgb: tuple[int, int, int]
    part: str
    collides_with: str = ""


# Transcribed from scripts/themes/render_real_variants_blender.py.  This is a mirror of
# renderer state and will go stale if the renderer is re-themed; ``--target-rgb`` overrides
# it, and O-15 never consults it because its agent genuinely is metadata-coloured.
_O39_VEHICLE = (
    PaletteEntry((215, 38, 38), "navigation_vehicle/field_quad", "goal_marker + goal_flag"),
    PaletteEntry((35, 40, 45), "terminal_cab/quad_wheel"),
)
_O39_ROBOT = (
    PaletteEntry((35, 190, 65), "robot_beacon", "start_marker"),
    PaletteEntry((35, 40, 45), "navigation_robot"),
)
_G12_AMBER = PaletteEntry((245, 150, 20), "agent_amber")
_G12_SILVER = PaletteEntry((150, 165, 172), "agent_silver")
_G12_DARK = PaletteEntry((35, 42, 48), "agent_dark")

AGENT_PALETTE: dict[str, dict[str, tuple[PaletteEntry, ...]]] = {
    "O-39": {
        "container_yard": _O39_VEHICLE,
        "corn_maze": _O39_VEHICLE,
        "hay_bale_maze": _O39_VEHICLE,
        "snow_paths": _O39_VEHICLE,
        "cattle_pens": _O39_VEHICLE,
        "warehouse_aisles": _O39_ROBOT,
        "hedge_maze": _O39_ROBOT,
        "library_stacks": _O39_ROBOT,
        "circuit_board": _O39_ROBOT,
        "refinery_pipes": _O39_ROBOT,
    },
    "G-12": {
        "car_park": (_G12_AMBER, PaletteEntry((232, 196, 40), "recovery_cab"), _G12_DARK),
        "container_slots": (_G12_AMBER, _G12_DARK),
        "seed_tray": (_G12_AMBER, _G12_SILVER, _G12_DARK),
        "solar_farm": (_G12_AMBER, _G12_SILVER, _G12_DARK),
        "construction_yard": (_G12_AMBER, PaletteEntry((40, 120, 55), "site_strobe"), _G12_DARK),
        "data_centre_floor": (_G12_AMBER, _G12_SILVER, _G12_DARK),
        # No amber part at all: these four are achromatic or earth-toned agents on busy
        # ground and are the weakest cases for a colour instrument.  Reported as such
        # rather than quietly attempted.
        "vending_machine": (_G12_SILVER, _G12_DARK),
        "chocolate_box": (PaletteEntry((196, 200, 206), "tong_steel"),),
        "allotment_plots": (PaletteEntry((146, 106, 62), "cart_timber"), _G12_DARK),
        "market_stalls": (_G12_SILVER, _G12_DARK),
    },
}

# Families whose agent takes its colour from metadata rather than from the theme palette.
METADATA_COLOUR_FAMILIES = {"O-15"}

# Families this instrument has nothing to say about: their answer is not a position.
NON_MOTION_REASON: dict[str, str] = {
    "O-17": "answer is a colour, not a trajectory",
    "O-18": "answer is a beam angle, not a trajectory",
}

# metadata.json symbols that are markers rather than movers.  ``backfill_keypoints.py``
# reads the same "start" symbol, so the two agree by construction.
MARKER_SYMBOLS = {"start", "end", "goal", "path"}


# --------------------------------------------------------------------------------------
# Colour maths.  Pure numpy: this module must stay importable and testable without cv2,
# which is not a declared dependency of the project and is absent from the dev env.
# --------------------------------------------------------------------------------------


def rgb_to_hsv(rgb: np.ndarray) -> np.ndarray:
    """Convert RGB to HSV without OpenCV.

    Args:
        rgb: Array shaped ``(..., 3)`` holding 0-255 RGB values of any numeric dtype.

    Returns:
        Array shaped ``(..., 3)`` where channel 0 is hue in degrees ``[0, 360)`` and
        channels 1 and 2 are saturation and value in ``[0, 1]``.  Hue is 0 for
        achromatic input, which is a convention, not a measurement -- callers must not
        compare hues of unsaturated pixels.
    """
    arr = np.asarray(rgb, dtype=np.float64) / 255.0
    red, green, blue = arr[..., 0], arr[..., 1], arr[..., 2]
    value = arr.max(axis=-1)
    minimum = arr.min(axis=-1)
    chroma = value - minimum
    # Guard the division rather than the result: a zero-chroma pixel has no hue and any
    # value we compute for it is discarded below.
    safe = np.where(chroma > 0, chroma, 1.0)
    which = arr.argmax(axis=-1)
    hue = np.where(
        which == 0,
        ((green - blue) / safe) % 6.0,
        np.where(which == 1, ((blue - red) / safe) + 2.0, ((red - green) / safe) + 4.0),
    )
    hue = np.where(chroma > 0, hue * 60.0, 0.0)
    saturation = np.where(value > 0, chroma / np.where(value > 0, value, 1.0), 0.0)
    return np.stack([hue % 360.0, saturation, value], axis=-1)


def hue_distance(left: np.ndarray, right: float) -> np.ndarray:
    """Shortest angular distance between hues, in degrees.

    Args:
        left: Hues in degrees.
        right: A single hue in degrees.

    Returns:
        Distances in ``[0, 180]``.
    """
    delta = np.abs(np.asarray(left, dtype=np.float64) - float(right)) % 360.0
    return np.minimum(delta, 360.0 - delta)


# --------------------------------------------------------------------------------------
# Connected components, also pure numpy.
# --------------------------------------------------------------------------------------


@dataclass
class ComponentSet:
    """Connected components of a binary mask.

    Attributes:
        areas: ``(K,)`` pixel count per component.
        centroids: ``(K, 2)`` centroid per component as ``(x, y)``, matching the pixel
            convention of ``gate_trajectory.track_point`` and ``world_to_pixel``.
        total_pixels: Pixels set in the mask, i.e. ``areas.sum()``.
        overflowed: True when the mask exceeded the labelling budget and was refused.  The
            component arrays are then empty and the frame is unmeasured -- it is NOT an
            empty mask, and the two must not be conflated.
    """

    areas: np.ndarray
    centroids: np.ndarray
    total_pixels: int
    overflowed: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Return the component set as a plain dictionary.

        Returns:
            A JSON-serialisable view of every field.
        """
        return {
            "areas": [int(a) for a in self.areas],
            "centroids": [[float(x), float(y)] for x, y in self.centroids],
            "total_pixels": int(self.total_pixels),
            "overflowed": self.overflowed,
        }


def _empty_components(overflowed: bool = False, total_pixels: int = 0) -> ComponentSet:
    """Build a component set holding nothing.

    Args:
        overflowed: Whether the emptiness is a refusal rather than an absence.
        total_pixels: Pixels that were set in the offending mask.

    Returns:
        A ``ComponentSet`` with zero components.
    """
    return ComponentSet(
        areas=np.zeros(0, dtype=np.int64),
        centroids=np.zeros((0, 2), dtype=np.float64),
        total_pixels=total_pixels,
        overflowed=overflowed,
    )


def label_components(
    mask: np.ndarray,
    connectivity: int = 8,
    max_pixels: int = DEFAULT_MAX_MASK_PIXELS,
) -> ComponentSet:
    """Find connected components of a boolean mask.

    Union-find over the set pixels only.  Labelling every pixel of a 1024-square frame in
    Python would be unusable, but a colour mask is sparse by construction, so the work
    scales with the agent rather than with the frame.

    Args:
        mask: 2-D boolean array.
        connectivity: 4 or 8.
        max_pixels: Refuse masks larger than this instead of labelling them.

    Returns:
        The components, sorted largest first.

    Raises:
        ValueError: If the mask is not 2-D or the connectivity is not 4 or 8.
    """
    if mask.ndim != 2:
        raise ValueError(f"mask must be 2-D, got shape {mask.shape}")
    if connectivity not in (4, 8):
        raise ValueError(f"connectivity must be 4 or 8, got {connectivity}")

    coords = np.argwhere(mask)
    count = int(coords.shape[0])
    if count == 0:
        return _empty_components()
    if count > max_pixels:
        logger.warning(
            "colour mask covers %d pixels (budget %d); refusing to label it", count, max_pixels
        )
        return _empty_components(overflowed=True, total_pixels=count)

    height, width = mask.shape
    index_grid = np.full(mask.shape, -1, dtype=np.int64)
    index_grid[coords[:, 0], coords[:, 1]] = np.arange(count)

    parent = list(range(count))

    def find(node: int) -> int:
        root = node
        while parent[root] != root:
            root = parent[root]
        while parent[node] != root:
            parent[node], node = root, parent[node]
        return root

    # Forward neighbours only; the reverse edges are implied by the union.
    offsets = ((0, 1), (1, 0)) if connectivity == 4 else ((0, 1), (1, 0), (1, 1), (1, -1))
    for delta_y, delta_x in offsets:
        neighbour_y = coords[:, 0] + delta_y
        neighbour_x = coords[:, 1] + delta_x
        inside = (
            (neighbour_y >= 0) & (neighbour_y < height) & (neighbour_x >= 0) & (neighbour_x < width)
        )
        neighbour = np.full(count, -1, dtype=np.int64)
        neighbour[inside] = index_grid[neighbour_y[inside], neighbour_x[inside]]
        linked = np.nonzero(neighbour >= 0)[0]
        for source, target in zip(linked.tolist(), neighbour[linked].tolist()):
            root_a, root_b = find(source), find(target)
            if root_a != root_b:
                parent[root_b] = root_a

    roots = np.fromiter((find(i) for i in range(count)), dtype=np.int64, count=count)
    _, compact = np.unique(roots, return_inverse=True)
    areas = np.bincount(compact)
    centre_x = np.bincount(compact, weights=coords[:, 1].astype(np.float64)) / areas
    centre_y = np.bincount(compact, weights=coords[:, 0].astype(np.float64)) / areas

    order = np.argsort(-areas)
    return ComponentSet(
        areas=areas[order].astype(np.int64),
        centroids=np.stack([centre_x[order], centre_y[order]], axis=1),
        total_pixels=count,
    )


# --------------------------------------------------------------------------------------
# Detection options and the model object.
# --------------------------------------------------------------------------------------


@dataclass
class DetectionOptions:
    """Thresholds and policy for colour detection.

    Attributes:
        hue_tolerance_deg: Half-width of the hue gate, for chromatic targets.
        sat_tolerance: Half-width of the saturation gate, for chromatic targets.
        val_tolerance: Half-width of the value gate, for chromatic targets.
        rgb_tolerance: Euclidean RGB radius used instead for achromatic targets.
        min_area_px: Components smaller than this are never reported.
        confident_area_px: Component size that earns full size confidence.
        connectivity: 4 or 8.
        exclude_static: Delete pixels that match the target in ``static_fraction`` or more
            of the frames.  Required for O-39, where the agent and a marker are the same
            RGB.  Turning it off makes a stationary agent findable and a marker collision
            unresolvable, in that order of priority.
        static_fraction: Fraction of frames at which a pixel counts as scenery.
        exclude_xy: Pixel centres of known static distractors to blank out, typically the
            manifest's ``key_points_pixels``.  Independent of ``exclude_static`` and
            usable together with it.
        exclude_radius_px: Radius of those exclusion discs.  Zero disables them.
        select: ``"largest"`` takes the biggest component; ``"nearest"`` takes the one
            closest to the previous confident centroid, which holds a small agent against
            a larger same-coloured distractor once the two have separated.
        max_mask_pixels: Labelling budget, per frame.
    """

    hue_tolerance_deg: float = DEFAULT_HUE_TOLERANCE_DEG
    sat_tolerance: float = DEFAULT_SAT_TOLERANCE
    val_tolerance: float = DEFAULT_VAL_TOLERANCE
    rgb_tolerance: float = DEFAULT_RGB_TOLERANCE
    min_area_px: int = DEFAULT_MIN_AREA_PX
    confident_area_px: int = DEFAULT_CONFIDENT_AREA_PX
    connectivity: int = 8
    exclude_static: bool = True
    static_fraction: float = DEFAULT_STATIC_FRACTION
    exclude_xy: tuple[tuple[float, float], ...] = ()
    exclude_radius_px: float = 0.0
    select: str = "largest"
    max_mask_pixels: int = DEFAULT_MAX_MASK_PIXELS

    def to_dict(self) -> dict[str, Any]:
        """Return the options as a plain dictionary.

        Returns:
            A JSON-serialisable view of every field.
        """
        return {
            "hue_tolerance_deg": self.hue_tolerance_deg,
            "sat_tolerance": self.sat_tolerance,
            "val_tolerance": self.val_tolerance,
            "rgb_tolerance": self.rgb_tolerance,
            "min_area_px": self.min_area_px,
            "confident_area_px": self.confident_area_px,
            "connectivity": self.connectivity,
            "exclude_static": self.exclude_static,
            "static_fraction": self.static_fraction,
            "exclude_xy": [[float(x), float(y)] for x, y in self.exclude_xy],
            "exclude_radius_px": self.exclude_radius_px,
            "select": self.select,
            "max_mask_pixels": self.max_mask_pixels,
        }


@dataclass
class ColourAgentModel:
    """A target colour plus its detection options.

    This occupies the ``model`` slot of ``gate_trajectory.track_point``, where a loaded
    CoTracker predictor would otherwise go, so ``track_point_by_colour`` is positionally
    interchangeable with it.

    Attributes:
        target_rgb: The agent's colour, 0-255.
        options: Thresholds and policy.
        label: Human-readable provenance for logs and reports.
    """

    target_rgb: tuple[int, int, int]
    options: DetectionOptions = field(default_factory=DetectionOptions)
    label: str = "colour"

    def is_chromatic(self) -> bool:
        """Report whether the target has a usable hue.

        Returns:
            True when hue-based matching applies; False when the target is grey, near
            black or near white and RGB distance is used instead.
        """
        _, saturation, value = rgb_to_hsv(np.asarray(self.target_rgb, dtype=np.float64))
        return bool(saturation >= ACHROMATIC_SATURATION and value >= ACHROMATIC_VALUE)

    def to_dict(self) -> dict[str, Any]:
        """Return the model as a plain dictionary.

        Returns:
            A JSON-serialisable view of every field.
        """
        return {
            "target_rgb": [int(c) for c in self.target_rgb],
            "chromatic": self.is_chromatic(),
            "label": self.label,
            "options": self.options.to_dict(),
        }


def colour_mask(
    frame: np.ndarray, target_rgb: Sequence[float], options: DetectionOptions | None = None
) -> np.ndarray:
    """Threshold one frame near a target colour.

    Chromatic targets are matched in HSV, because a rendered pixel is albedo times
    irradiance and only its hue survives that intact.  Achromatic targets have no
    meaningful hue and are matched on RGB distance instead -- half of G-12's agents are
    dark grey or silver, so this branch carries real traffic.

    Args:
        frame: ``(H, W, 3)`` RGB frame, 0-255.
        target_rgb: The colour to find, 0-255.
        options: Thresholds; defaults are used when omitted.

    Returns:
        ``(H, W)`` boolean mask of matching pixels.

    Raises:
        ValueError: If the frame is not ``(H, W, 3)``.
    """
    options = options or DetectionOptions()
    if frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError(f"frame must be (H, W, 3), got shape {frame.shape}")

    target = np.asarray(target_rgb, dtype=np.float64)
    target_hue, target_sat, target_val = rgb_to_hsv(target)

    if not (target_sat >= ACHROMATIC_SATURATION and target_val >= ACHROMATIC_VALUE):
        distance = np.linalg.norm(frame.astype(np.float64) - target, axis=-1)
        return distance <= options.rgb_tolerance

    hsv = rgb_to_hsv(frame)
    return (
        (hue_distance(hsv[..., 0], float(target_hue)) <= options.hue_tolerance_deg)
        & (np.abs(hsv[..., 1] - target_sat) <= options.sat_tolerance)
        & (np.abs(hsv[..., 2] - target_val) <= options.val_tolerance)
    )


def disc_mask(
    shape: tuple[int, int], centres: Sequence[Sequence[float]], radius: float
) -> np.ndarray:
    """Build a mask covering discs around given pixel centres.

    Args:
        shape: ``(H, W)`` of the frame.
        centres: Disc centres as ``(x, y)`` pixel coordinates.
        radius: Disc radius in pixels.

    Returns:
        ``(H, W)`` boolean mask, all False when there are no centres or the radius is
        not positive.
    """
    height, width = shape
    covered = np.zeros(shape, dtype=bool)
    if radius <= 0 or not len(centres):
        return covered
    grid_y, grid_x = np.ogrid[:height, :width]
    for centre in centres:
        covered |= (
            (grid_x - float(centre[0])) ** 2 + (grid_y - float(centre[1])) ** 2
        ) <= radius**2
    return covered


# --------------------------------------------------------------------------------------
# The track.
# --------------------------------------------------------------------------------------


@dataclass
class AgentTrack:
    """Per-frame colour detections for one clip.

    Attributes:
        centroids: ``(T, 2)`` agent position per frame as ``(x, y)`` in full-resolution
            pixels.  A frame where the colour was **absent** holds ``NaN``, never a
            guess -- an unmeasured frame has to be reportable as unmeasured.
        confidence: ``(T,)`` in ``[0, 1]``.  Zero whenever the centroid is ``NaN``.
        areas: ``(T,)`` pixel area of the selected component.
        separation: ``(T,)`` how clear-cut the choice between candidates was, in
            ``[0, 1]``, measured against **the criterion that actually made the choice**:
            relative area under ``select="largest"``, relative distance under
            ``select="nearest"``.  1.0 means there was no rival; 0.5 means two candidates
            were indistinguishable on that criterion and the pick was a coin flip.
        status: ``(T,)`` list of per-frame outcomes: ``"ok"``, ``"absent"``,
            ``"too-small"`` or ``"mask-overflow"``.
        target_rgb: The colour that was searched for.
        static_pixels_removed: Pixels deleted as scenery by temporal rejection.
        scale: Full-resolution pixels per detection pixel, 1.0 when undownscaled.
        notes: Provenance and warnings worth carrying into a report.
    """

    centroids: np.ndarray
    confidence: np.ndarray
    areas: np.ndarray
    separation: np.ndarray
    status: list[str]
    target_rgb: tuple[int, int, int]
    static_pixels_removed: int = 0
    scale: float = 1.0
    notes: list[str] = field(default_factory=list)

    @property
    def n_frames(self) -> int:
        """Number of frames in the track.

        Returns:
            The frame count.
        """
        return int(self.confidence.shape[0])

    def confident(self, min_confidence: float = CONFIDENT_FRAME) -> np.ndarray:
        """Boolean mask of frames that located the agent.

        Args:
            min_confidence: Bar a frame must clear.

        Returns:
            ``(T,)`` boolean array.
        """
        return (self.confidence >= min_confidence) & np.isfinite(self.centroids).all(axis=1)

    def measured_fraction(self, min_confidence: float = CONFIDENT_FRAME) -> float:
        """Fraction of frames that located the agent.

        Args:
            min_confidence: Bar a frame must clear.

        Returns:
            A value in ``[0, 1]``; 0.0 for an empty track.
        """
        if self.n_frames == 0:
            return 0.0
        return float(self.confident(min_confidence).mean())

    def is_measured(
        self,
        min_confidence: float = CONFIDENT_FRAME,
        min_fraction: float = MIN_MEASURED_FRACTION,
        require_final: bool = True,
    ) -> bool:
        """Decide whether this track is evidence about where the agent ended up.

        This is the whole point of the confidence channel: a caller that ignores it and
        reads ``centroids[-1]`` will be reading a carried-forward value and will not know
        it.

        **The final frame is required and the first deliberately is not.**  On O-39 the
        agent starts parked *on* the start marker, and in five stagings the two are the
        same RGB, so frame 0 is genuinely undecidable -- static rejection removes the
        marker and takes the overlapping agent with it.  That is geometry, not a defect,
        and it costs nothing: the start position is already known analytically from the
        manifest's ``key_points_pixels``.  What no one else can supply is the endpoint,
        which is exactly what the gate compares.  Callers wanting a pixel-measured start
        should check ``status[0] == "ok"`` explicitly.

        Args:
            min_confidence: Bar a single frame must clear to count as located.
            min_fraction: Fraction of frames that must clear it.
            require_final: Require the last frame to be located, so the endpoint is
                measured rather than carried forward.

        Returns:
            True when the caller may treat the track as a measurement.
        """
        located = self.confident(min_confidence)
        if self.n_frames == 0 or located.mean() < min_fraction:
            return False
        return bool(located[-1]) if require_final else True

    def endpoints(
        self, min_confidence: float = CONFIDENT_FRAME
    ) -> tuple[np.ndarray | None, np.ndarray | None]:
        """First and last confident positions.

        Args:
            min_confidence: Bar a frame must clear.

        Returns:
            ``(start, end)`` as ``(x, y)`` arrays, either of which is None when no frame
            cleared the bar.
        """
        indices = np.nonzero(self.confident(min_confidence))[0]
        if indices.size == 0:
            return None, None
        return self.centroids[indices[0]], self.centroids[indices[-1]]

    def travelled_px(self, min_confidence: float = CONFIDENT_FRAME) -> float:
        """Total path length over the confident frames.

        Gaps are bridged by joining the confident frames either side, which is the
        conservative choice: it can only under-report the path's wiggle, never invent
        motion that was not observed.

        Args:
            min_confidence: Bar a frame must clear.

        Returns:
            Distance in full-resolution pixels; 0.0 when fewer than two frames are
            confident.
        """
        indices = np.nonzero(self.confident(min_confidence))[0]
        if indices.size < 2:
            return 0.0
        points = self.centroids[indices]
        return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())

    def displacement_px(self, min_confidence: float = CONFIDENT_FRAME) -> float:
        """Straight-line distance from the first confident position to the last.

        Args:
            min_confidence: Bar a frame must clear.

        Returns:
            Distance in full-resolution pixels; 0.0 when no frame is confident.
        """
        start, end = self.endpoints(min_confidence)
        if start is None or end is None:
            return 0.0
        return float(math.hypot(end[0] - start[0], end[1] - start[1]))

    def filled_centroids(self, min_confidence: float = CONFIDENT_FRAME) -> np.ndarray:
        """Centroids with unmeasured frames carried forward from the last confident one.

        Provided **only** for callers that need a hole-free series, such as the
        ``track_point`` adapter.  The filled values are not measurements and the paired
        confidence array is the record of which frames are which.  Leading unmeasured
        frames are back-filled from the first confident frame; if no frame is confident at
        all the series is all-``NaN`` and the caller must not use it.

        Args:
            min_confidence: Bar a frame must clear.

        Returns:
            ``(T, 2)`` array.
        """
        located = self.confident(min_confidence)
        filled = self.centroids.copy()
        if not located.any():
            filled[:] = np.nan
            return filled
        first = int(np.nonzero(located)[0][0])
        filled[:first] = self.centroids[first]
        last_good = self.centroids[first]
        for index in range(first, self.n_frames):
            if located[index]:
                last_good = self.centroids[index]
            else:
                filled[index] = last_good
        return filled

    def to_dict(self) -> dict[str, Any]:
        """Return the track as a plain dictionary.

        Returns:
            A JSON-serialisable view.  Unmeasured centroids serialise as ``null`` rather
            than as ``NaN``, which is not valid JSON and which readers coerce silently.
        """
        start, end = self.endpoints()
        return {
            "target_rgb": [int(c) for c in self.target_rgb],
            "n_frames": self.n_frames,
            "measured_fraction": self.measured_fraction(),
            "is_measured": self.is_measured(),
            "start_xy": None if start is None else [float(start[0]), float(start[1])],
            "end_xy": None if end is None else [float(end[0]), float(end[1])],
            "travelled_px": self.travelled_px(),
            "displacement_px": self.displacement_px(),
            "static_pixels_removed": int(self.static_pixels_removed),
            "scale": float(self.scale),
            "status_counts": {name: self.status.count(name) for name in sorted(set(self.status))},
            "confidence": [float(c) for c in self.confidence],
            "centroids": [
                None if not np.isfinite(point).all() else [float(point[0]), float(point[1])]
                for point in self.centroids
            ],
            "areas": [int(a) for a in self.areas],
            "notes": list(self.notes),
        }


def _subsample(frames: np.ndarray, max_side: int) -> tuple[np.ndarray, float, float]:
    """Reduce a clip by integer striding.

    Striding rather than area-resampling keeps the colours exact -- an interpolated pixel
    on the boundary between the agent and the ground is a colour that exists nowhere in
    the scene and would be matched or missed for no physical reason.

    Args:
        frames: ``(T, H, W, 3)`` frames.
        max_side: Longest side to reduce to; 0 or negative leaves the clip alone.

    Returns:
        The strided frames, the stride as a float, and the pixel-centre offset that maps
        a strided coordinate back to full resolution.
    """
    if max_side <= 0:
        return frames, 1.0, 0.0
    longest = max(frames.shape[1], frames.shape[2])
    step = max(1, int(math.ceil(longest / max_side)))
    if step == 1:
        return frames, 1.0, 0.0
    return frames[:, ::step, ::step], float(step), (step - 1) / 2.0


def detect_agent_track(
    frames: np.ndarray,
    target_rgb: Sequence[float],
    options: DetectionOptions | None = None,
    seed_xy: tuple[float, float] | None = None,
    max_side: int = 0,
) -> AgentTrack:
    """Locate the agent in every frame of a clip by its colour.

    Two passes over the clip.  The first counts, per pixel, how many frames match the
    target colour; pixels that match nearly always are scenery and are deleted.  The
    second thresholds again, applies that deletion plus any explicit exclusion discs,
    labels what is left and takes one component per frame.

    The two-pass shape is deliberate: holding a ``(T, H, W)`` mask stack for an 80-frame
    1024-square clip is 84 MB, and the second threshold is cheap.

    Args:
        frames: ``(T, H, W, 3)`` uint8 RGB frames.
        target_rgb: The agent's colour, 0-255.
        options: Thresholds and policy; defaults are used when omitted.
        seed_xy: Full-resolution pixel position of the agent on frame 0.  Required by the
            ``"nearest"`` selection policy and otherwise ignored.
        max_side: Longest side to stride the clip down to before detecting; 0 keeps full
            resolution.  Centroids are always returned in full-resolution pixels.

    Returns:
        The per-frame track.

    Raises:
        ValueError: If ``frames`` is not ``(T, H, W, 3)``, or the selection policy is
            unknown, or ``"nearest"`` was requested without a seed.
    """
    options = options or DetectionOptions()
    frames = np.asarray(frames)
    if frames.ndim != 4 or frames.shape[3] != 3:
        raise ValueError(f"frames must be (T, H, W, 3), got shape {frames.shape}")
    if options.select not in ("largest", "nearest"):
        raise ValueError(f"select must be 'largest' or 'nearest', got {options.select!r}")
    if options.select == "nearest" and seed_xy is None:
        raise ValueError("select='nearest' needs seed_xy to anchor the first frame")

    working, stride, offset = _subsample(frames, max_side)
    n_frames = int(working.shape[0])
    shape = (int(working.shape[1]), int(working.shape[2]))
    notes: list[str] = []
    if stride > 1.0:
        notes.append(f"detected at stride {stride:.0f}; centroids rescaled to full resolution")

    # Pass 1: how often does each pixel match?
    static = np.zeros(shape, dtype=bool)
    if options.exclude_static and n_frames > 1:
        hits = np.zeros(shape, dtype=np.int32)
        for frame in working:
            hits += colour_mask(frame, target_rgb, options)
        static = hits >= max(1, int(math.ceil(options.static_fraction * n_frames)))
        if static.any():
            notes.append(
                f"temporal rejection deleted {int(static.sum())} pixels that matched the "
                f"target in >={options.static_fraction:.0%} of frames"
            )
    elif options.exclude_static:
        notes.append(
            "temporal rejection skipped: a single frame cannot separate mover from scenery"
        )

    excluded = disc_mask(
        shape,
        [(x / stride, y / stride) for x, y in options.exclude_xy],
        options.exclude_radius_px / stride,
    )
    suppressed = static | excluded

    centroids = np.full((n_frames, 2), np.nan, dtype=np.float64)
    confidence = np.zeros(n_frames, dtype=np.float64)
    areas = np.zeros(n_frames, dtype=np.int64)
    separation = np.zeros(n_frames, dtype=np.float64)
    status: list[str] = []
    previous = None if seed_xy is None else np.array([seed_xy[0] / stride, seed_xy[1] / stride])

    # Pass 2: threshold again, subtract the scenery, label, choose.
    for index, frame in enumerate(working):
        mask = colour_mask(frame, target_rgb, options) & ~suppressed
        components = label_components(mask, options.connectivity, options.max_mask_pixels)
        if components.overflowed:
            status.append("mask-overflow")
            continue
        if components.areas.size == 0:
            status.append("absent")
            continue

        # Only components that are plausibly the agent compete at all; a two-pixel speck
        # must neither win on proximity nor count as a rival.
        eligible = np.nonzero(components.areas >= options.min_area_px)[0]
        if eligible.size == 0:
            status.append("too-small")
            continue

        if options.select == "nearest" and previous is not None:
            distances = np.linalg.norm(components.centroids[eligible] - previous, axis=1)
            rank = np.argsort(distances)
            chosen = int(eligible[rank[0]])
            # Separation is measured against the criterion that MADE the choice.  Scoring
            # a proximity pick on its share of the colour mass instead punishes the right
            # answer for the size of the distractor it just rejected: a 64 px agent picked
            # out from beside a 196 px marker scored 0.25 and fell under the confidence
            # bar despite being correctly and unambiguously identified.
            if rank.size > 1:
                near, next_near = float(distances[rank[0]]), float(distances[rank[1]])
                total = near + next_near
                separation[index] = next_near / total if total > 0 else 0.5
            else:
                separation[index] = 1.0
        else:
            chosen = int(eligible[0])  # label_components sorts largest first
            area = float(components.areas[chosen])
            rival = float(components.areas[eligible[1]]) if eligible.size > 1 else 0.0
            separation[index] = area / (area + rival)

        area_px = int(components.areas[chosen])
        centroids[index] = components.centroids[chosen] * stride + offset
        areas[index] = area_px
        confidence[index] = (
            min(1.0, area_px / max(1, options.confident_area_px)) * separation[index]
        )
        previous = components.centroids[chosen]
        status.append("ok")

    return AgentTrack(
        centroids=centroids,
        confidence=confidence,
        areas=areas,
        separation=separation,
        status=status,
        target_rgb=(int(target_rgb[0]), int(target_rgb[1]), int(target_rgb[2])),
        static_pixels_removed=int(static.sum()),
        scale=stride,
        notes=notes,
    )


def track_point_by_colour(
    frames: np.ndarray,
    start_xy: tuple[float, float],
    model: ColourAgentModel,
    max_side: int = DEFAULT_TRACK_MAX_SIDE,
) -> tuple[np.ndarray, np.ndarray]:
    """Drop-in replacement for ``gate_trajectory.track_point`` that uses colour.

    Positionally identical to ``track_point``: the ``model`` slot takes a
    ``ColourAgentModel`` where CoTracker's predictor would go, and the return is the same
    ``(T, 2)`` positions plus ``(T,)`` per-frame quality, which ``gate_trajectory`` already
    averages into ``visible_fraction`` and tests against ``MIN_VISIBLE_FRACTION``.

    **Two safety properties matter for that integration.**  Unmeasured frames are carried
    forward so the series has no holes -- a ``NaN`` would propagate into the gate's
    endpoint comparison, and every comparison against ``NaN`` is False, so a broken clip
    would slide past the tolerance check as a pass.  And when *no* frame is confident, the
    returned positions are all ``start_xy``: confidence is then uniformly zero, which
    trips ``MIN_VISIBLE_FRACTION``, and the track is perfectly static, which independently
    trips ``DEAD_TRACK_FRACTION``.  Both of the gate's guards fire, so the clip is reported
    skipped and never passed.

    Args:
        frames: ``(T, H, W, 3)`` uint8 RGB frames.
        start_xy: Pixel coordinate of the agent on frame 0, in full-resolution pixels.
        model: The target colour and its detection options.
        max_side: Longest side the clip is strided down to before detecting.

    Returns:
        A ``(T, 2)`` array of positions in full-resolution pixels and a ``(T,)`` array of
        per-frame confidence.
    """
    track = detect_agent_track(
        frames,
        model.target_rgb,
        options=model.options,
        seed_xy=start_xy,
        max_side=max_side,
    )
    positions = track.filled_centroids()
    if not np.isfinite(positions).all():
        logger.warning(
            "colour %s never located in any frame; returning the seed so the caller's "
            "static-track and visibility guards both fire",
            model.target_rgb,
        )
        positions = np.tile(np.asarray(start_xy, dtype=np.float64), (track.n_frames, 1))
    return positions, track.confidence


# --------------------------------------------------------------------------------------
# Working out which colour to look for.
# --------------------------------------------------------------------------------------


@dataclass
class TargetResolution:
    """Which colour to search for, where it came from, and what it collides with.

    Attributes:
        rgb: The chosen target colour.
        source: ``"metadata"``, ``"palette"``, ``"calibrated"`` or ``"explicit"``.
        part: Which part of the agent this colour paints.
        collisions: Static scene elements painted the same colour.  Non-empty means colour
            alone cannot separate agent from scenery and temporal rejection is doing the
            separating.
        alternates: Other colours on the same agent, in preference order, for a caller
            that wants to retry.
        warnings: Anything a reader of the result needs to know.
    """

    rgb: tuple[int, int, int]
    source: str
    part: str = ""
    collisions: list[str] = field(default_factory=list)
    alternates: list[tuple[int, int, int]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return the resolution as a plain dictionary.

        Returns:
            A JSON-serialisable view of every field.
        """
        return {
            "rgb": [int(c) for c in self.rgb],
            "source": self.source,
            "part": self.part,
            "collisions": list(self.collisions),
            "alternates": [[int(c) for c in rgb] for rgb in self.alternates],
            "warnings": list(self.warnings),
        }


def agent_colour_from_metadata(metadata: dict[str, Any]) -> tuple[int, int, int] | None:
    """Read the mover's colour out of a clip's metadata.

    Only meaningful for families whose renderer actually paints the agent from metadata --
    O-15.  Entries whose ``symbol`` names a marker are skipped, so a start or goal pad
    sharing a cell with the agent is never mistaken for it.

    Args:
        metadata: Parsed ``metadata.json``.

    Returns:
        The first non-marker object's RGB, or None when no such object carries a colour.
    """
    for obj in metadata.get("parameters", {}).get("objects", []):
        if str(obj.get("symbol", "")).lower() in MARKER_SYMBOLS:
            continue
        colour = obj.get("color")
        if colour and len(colour) >= 3:
            return (int(colour[0]), int(colour[1]), int(colour[2]))
    return None


def calibrate_target_rgb(
    frame: np.ndarray, xy: tuple[float, float], radius: float = 6.0
) -> tuple[int, int, int]:
    """Sample what the renderer actually produced at a known pixel.

    The palette and the metadata both record *albedo*.  The rendered pixel is albedo times
    irradiance and then through the AgX view transform, which desaturates saturated colour
    on the way out, so the two differ.  Sampling closes that gap -- but only if the caller
    is certain the agent is what sits at ``xy``.  On O-39 the agent starts **on top of**
    the start marker, so calibrating at the start cell can sample the marker instead; it is
    off by default for that reason.

    Args:
        frame: ``(H, W, 3)`` RGB frame.
        xy: Pixel to sample around, as ``(x, y)``.
        radius: Sampling disc radius in pixels.

    Returns:
        The median RGB in the disc.

    Raises:
        ValueError: If the disc falls entirely outside the frame.
    """
    inside = disc_mask((frame.shape[0], frame.shape[1]), [xy], radius)
    if not inside.any():
        raise ValueError(f"sampling disc at {xy} r={radius} lies outside the frame")
    return tuple(int(round(c)) for c in np.median(frame[inside], axis=0))  # type: ignore[return-value]


def resolve_target_rgb(
    family: str,
    variant: str,
    metadata: dict[str, Any] | None = None,
    explicit_rgb: Sequence[float] | None = None,
) -> TargetResolution:
    """Decide which colour identifies the agent for a given clip.

    Args:
        family: VBVR family id, e.g. ``"O-39"``.
        variant: Staging variant id, e.g. ``"hedge_maze"``.
        metadata: Parsed ``metadata.json``, needed only for metadata-coloured families.
        explicit_rgb: Caller override, which wins over everything.

    Returns:
        The chosen colour and its provenance.

    Raises:
        ValueError: If no colour can be established for this family and variant.
    """
    if explicit_rgb is not None:
        return TargetResolution(
            rgb=(int(explicit_rgb[0]), int(explicit_rgb[1]), int(explicit_rgb[2])),
            source="explicit",
            part="caller-supplied",
        )

    if family in NON_MOTION_REASON:
        raise ValueError(f"{family}: {NON_MOTION_REASON[family]}; nothing here to detect")

    if family in METADATA_COLOUR_FAMILIES:
        colour = agent_colour_from_metadata(metadata or {})
        if colour is None:
            raise ValueError(f"{family}/{variant}: metadata carries no non-marker object colour")
        return TargetResolution(rgb=colour, source="metadata", part="moving_object")

    entries = AGENT_PALETTE.get(family, {}).get(variant)
    if not entries:
        raise ValueError(
            f"{family}/{variant}: not in the agent palette and not a metadata-coloured "
            "family; pass an explicit target colour"
        )
    primary = entries[0]
    warnings: list[str] = []
    if primary.collides_with:
        warnings.append(
            f"the agent's {primary.part} is painted the same RGB as the {primary.collides_with}; "
            "colour alone cannot separate them and temporal rejection must stay enabled"
        )
    model = ColourAgentModel(primary.rgb)
    if not model.is_chromatic():
        warnings.append(
            f"target {primary.rgb} is achromatic; matched on RGB distance, which is weaker "
            "than hue matching against a busy background"
        )
    return TargetResolution(
        rgb=primary.rgb,
        source="palette",
        part=primary.part,
        collisions=[primary.collides_with] if primary.collides_with else [],
        alternates=[entry.rgb for entry in entries[1:]],
        warnings=warnings,
    )


def load_video(path: Path) -> np.ndarray:
    """Decode a clip to a uint8 RGB array.

    Deliberately duplicated from ``gate_trajectory`` rather than imported: that module is
    the intended *consumer* of this one, and importing it back would make the pair
    circular.  cv2 is imported lazily so the rest of this module stays usable without it.

    Args:
        path: Path to an mp4.

    Returns:
        Frames as ``(T, H, W, 3)`` RGB uint8.

    Raises:
        RuntimeError: If the clip cannot be decoded or is empty.
    """
    import cv2

    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    capture.release()
    if not frames:
        raise RuntimeError(f"decoded no frames from {path}")
    return np.stack(frames)


def detect_clip(
    clip_dir: Path,
    explicit_rgb: Sequence[float] | None = None,
    options: DetectionOptions | None = None,
    max_side: int = 0,
    exclude_key_points: bool = False,
    exclude_radius_px: float = 0.0,
) -> dict[str, Any]:
    """Detect the agent throughout one rendered clip directory.

    Args:
        clip_dir: Directory holding ``ground_truth.mp4``, ``render_manifest.json`` and
            ``metadata.json``.
        explicit_rgb: Override the resolved target colour.
        options: Detection thresholds and policy.
        max_side: Longest side to stride down to; 0 keeps full resolution.
        exclude_key_points: Blank out discs at the manifest's ``key_points_pixels``.  Those
            come from the orthographic projection verified in ``backfill_keypoints.py`` to
            0.000 px, so they land exactly on the markers.  Off by default because the
            agent *starts* on the start key point.
        exclude_radius_px: Radius of those discs.

    Returns:
        A JSON-serialisable report holding the resolution, the track and the verdict.
    """
    manifest = json.loads((clip_dir / "render_manifest.json").read_text())
    family = str(manifest["family"])
    variant = str(manifest["variant_id"])
    metadata_path = clip_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text()) if metadata_path.is_file() else {}

    resolution = resolve_target_rgb(family, variant, metadata, explicit_rgb)
    for warning in resolution.warnings:
        logger.warning("%s/%s: %s", family, variant, warning)

    key_points = manifest.get("key_points_pixels") or {}
    seed = key_points.get("start_cell") or key_points.get("initial_center")
    seed_xy = (float(seed[0]), float(seed[1])) if seed else None

    options = options or DetectionOptions()
    if exclude_key_points and exclude_radius_px > 0:
        options.exclude_xy = tuple(
            (float(point[0]), float(point[1])) for point in key_points.values() if point
        )
        options.exclude_radius_px = exclude_radius_px
    if options.select == "nearest" and seed_xy is None:
        logger.warning("no start key point in the manifest; falling back to select='largest'")
        options.select = "largest"

    frames = load_video(clip_dir / "ground_truth.mp4")
    track = detect_agent_track(
        frames, resolution.rgb, options=options, seed_xy=seed_xy, max_side=max_side
    )

    expected = None
    goal = key_points.get("goal_cell") or key_points.get("final_center")
    if seed_xy and goal:
        expected = float(math.hypot(float(goal[0]) - seed_xy[0], float(goal[1]) - seed_xy[1]))

    return {
        "clip": str(clip_dir),
        "family": family,
        "variant": variant,
        "target": resolution.to_dict(),
        "options": options.to_dict(),
        "seed_xy": list(seed_xy) if seed_xy else None,
        "expected_displacement_px": expected,
        "track": track.to_dict(),
    }


def parse_args() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--clip", type=Path, required=True, help="Clip directory to inspect.")
    parser.add_argument(
        "--target-rgb",
        default="",
        help="Override the agent colour as R,G,B (0-255) instead of resolving it.",
    )
    parser.add_argument(
        "--select",
        choices=("largest", "nearest"),
        default="largest",
        help="Which component to take when several match the colour.",
    )
    parser.add_argument(
        "--no-static-rejection",
        action="store_true",
        help="Keep pixels that match the colour in almost every frame. Only safe when the "
        "agent's colour appears nowhere else in the scene, which is false for all of O-39.",
    )
    parser.add_argument(
        "--exclude-key-points",
        action="store_true",
        help="Also blank discs at the manifest key points (the markers).",
    )
    parser.add_argument(
        "--exclude-radius",
        type=float,
        default=0.0,
        help="Radius in pixels of those exclusion discs.",
    )
    parser.add_argument(
        "--max-side",
        type=int,
        default=0,
        help="Stride the clip down to this longest side; 0 keeps full resolution.",
    )
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON output path.")
    return parser.parse_args()


def main() -> None:
    """Report the agent's start, end and travelled distance for one clip."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()

    explicit = None
    if args.target_rgb:
        explicit = [int(part) for part in args.target_rgb.split(",")]
        if len(explicit) != 3:
            raise SystemExit(f"--target-rgb needs three values, got {args.target_rgb!r}")

    options = DetectionOptions(select=args.select, exclude_static=not args.no_static_rejection)
    result = detect_clip(
        args.clip,
        explicit_rgb=explicit,
        options=options,
        max_side=args.max_side,
        exclude_key_points=args.exclude_key_points,
        exclude_radius_px=args.exclude_radius,
    )

    track = result["track"]
    logger.info("clip      %s", result["clip"])
    logger.info("family    %s / %s", result["family"], result["variant"])
    logger.info("target    RGB %s from %s", track["target_rgb"], result["target"]["source"])
    for warning in result["target"]["warnings"]:
        logger.warning("target    %s", warning)
    for note in track["notes"]:
        logger.info("note      %s", note)
    logger.info(
        "measured  %.2f of %d frames  (%s)",
        track["measured_fraction"],
        track["n_frames"],
        track["status_counts"],
    )
    if track["is_measured"]:
        logger.info("start     %s px", [round(c, 1) for c in track["start_xy"]])
        logger.info("end       %s px", [round(c, 1) for c in track["end_xy"]])
        logger.info("travelled %.1f px along the path", track["travelled_px"])
        logger.info("displaced %.1f px start to end", track["displacement_px"])
        if result["expected_displacement_px"]:
            logger.info(
                "expected  %.1f px start to end, from the manifest key points",
                result["expected_displacement_px"],
            )
    else:
        # An unmeasured clip is not a clean clip.  Say so, and say why.
        logger.warning(
            "UNMEASURED: only %.2f of frames located the colour (bar %.2f); this clip is "
            "evidence of nothing and must not be scored",
            track["measured_fraction"],
            MIN_MEASURED_FRACTION,
        )

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2))
        logger.info("wrote %s", args.report)


if __name__ == "__main__":
    main()
