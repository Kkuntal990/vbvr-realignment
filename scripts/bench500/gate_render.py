#!/usr/bin/env python3
"""Hard gates and soft quality metrics for one bench500 Blender render (interface doc §6).

A render is checked against the latent state recovered from the bench clip, never against
the abstract pixels: the ID pass (``idpass.npz``) says where every bound object landed, the
camera in ``render.json`` projects the state's abstract coordinates into render pixels, and
the decoded ``video.mp4`` supplies colour, contrast and temporal stability.

Every gate reports the value it measured and the threshold it compared against, per gated
layer, so a failure can be read without re-running anything. Each defect is attributed to
exactly one gate by construction:

* frames that ``technical`` flags as black or white are excluded from the content gates;
* ``placement``, ``silhouette``, ``colour`` and ``visibility`` read only frames where the
  object is present in both the state and the ID pass (absence is ``presence``'s job);
* ``silhouette`` aligns centroids before the IoU (position is ``placement``'s job);
* ``stability`` excludes a dilated region around every object that moved in the pair.

Example:
    python scripts/bench500/gate_render.py --root outputs/bench500-blender --unit O-27/00000/0

    python scripts/bench500/gate_render.py \
        --render outputs/bench500-blender/renders/O-27/00000/0 \
        --plan outputs/bench500-blender/plans/O-27/00000/0.json \
        --state outputs/bench500-blender/state/O-27/00000/state.json \
        --out outputs/bench500-blender/gates/O-27/00000/0.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine_geometry as eg  # noqa: E402
import presentation as pr  # noqa: E402

logger = logging.getLogger(__name__)

SCHEMA = "bench500-gate/v3"
GATE_VERSION = "natural-v3.0"
# v2 records (real-v2.0) keep their own schema and gate tuple byte for byte, so the 1,813-record
# v1/v2 corpus on disk stays readable and comparable; ``hard_gates_for`` dispatches on schema.
SCHEMA_V2 = "bench500-gate/v2"
GATE_VERSION_V2 = "real-v2.0"
# A v1 plan is gated by the v1 instrument byte-for-byte (SPEC §4.4), and its record says so:
# a v1-plan record carries the schema and version the frozen v1 instrument wrote, so a gate
# file this code writes for a v1 plan is indistinguishable from one written before real-v2
# (``tests/fixtures/bench500/gate_render_2026_09_16_1.py`` is that instrument; the test
# asserts byte equality). Only v2 plans (``gate_real.plan_is_v2``) carry SCHEMA_V2 /
# GATE_VERSION_V2, and only ``--v3`` (which requires a v2 plan) carries SCHEMA / GATE_VERSION.
V1_SCHEMA = "bench500-gate/v1"
V1_GATE_VERSION = "2026-09-16.1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CARDS = REPO_ROOT / "configs" / "bench500" / "families"

WORLD_SIDE = 10.0
QUARTER = 4
PIXEL_CENTRE = 0.5

# format
FPS_ABS_TOL = 0.01
FPS_REL_TOL = 0.001
# technical (display luma Y' = Rec.709 weights on sRGB-encoded values, 0..1)
LUMA_MIN = 0.08
LUMA_MAX = 0.92
BLACK_P99 = 0.04
WHITE_P1 = 0.96
# placement
PLACEMENT_MIN_PX = 6.0
PLACEMENT_DIAG_FRAC = 0.015
PARTIAL_AREA_FRAC = 0.5
PARTIAL_BAD_MAX_FRAC = 0.02
STROKE_MIN_ASPECT = 8.0  # a layer this elongated (and thin on screen) is placed by its box
SPECK_BOX_MARGIN_PX = 2.0  # a speck's ID centroid may sit this far outside the layer's box
# presence
PRESENCE_MIN_AGREE = 0.98
PRESENCE_MIN_AREA_PX = 12.0
PRESENCE_MIN_THICKNESS_PX = 1.0  # a layer thinner than this on screen may miss every pixel centre
PRESENCE_EXCUSE_MAX_FRAC = 0.25
OCCLUDED_FRAC = 0.90
# A layer the RENDER buries under another built pass (whatever its abstract colour) is excused
# on at most this share of the frames it exists on: past it the object really is buried.
RENDER_OCCLUDED_MAX_FRAC = 0.25
MIN_MEASURABLE_AREA_PX = 24.0
# silhouette
SILHOUETTE_MIN = 0.50
SILHOUETTE_MIN_EXACT = 0.75
# v3: how far under its DECLARED footprint IoU a build may read before silhouette reports LOW
# (``descriptor.footprint[<view>].iou``; the constants above become the floor and the default).
SILHOUETTE_DECLARED_MARGIN = 0.10
EXACT_FOOTPRINT_ARCHETYPES = frozenset({"extruded_slab", "tile", "decal_paint", "decal_print"})
THIN_AREA_CELLS = 24
SIL_MIN_CELLS = 8
SIL_MIN_THICKNESS_PX = 8.0
# colour
HUE_MAX_DEG = 18.0
DE00_MAX_EXACT = 8.0
ACHROMATIC_TARGET_CHROMA = 12.0
ACHROMATIC_MAX_CHROMA = 20.0
ACHROMATIC_CORE_DARK_V = 0.35
ACHROMATIC_CORE_LIGHT_V = 0.75
ACHROMATIC_CORE_FRACTION = 0.5
# An achromatic stroke thinner than this on screen (presented width) is read after removing the
# chroma its neighbours bleed into it (``bleed_compensated``): 4:2:0 carries chroma at 2 px and
# the pixel filter mixes another pixel, so a 3 px stroke owns no chroma sample.
BLEED_STROKE_MAX_PX = 6.0
BLEED_RING_PX = (2, 5)  # neighbour ring around the stroke's pixels: inner, outer radius
BLEED_WINDOW_PX = 9  # neighbour chroma is averaged over the ring pixels in this window
DIFFUSE_MIN_SAT = 0.20
PASTEL_SAT_FRACTION = 0.4  # a pastel target's floor: this share of its own saturation ...
PASTEL_MIN_SAT = 0.04  # ... but never below this (hue is noise under it)
COVERED_CHECK_FRAC = 0.9  # ID pass under this share of the state area: check state cover
DIFFUSE_MIN_VAL = 0.12
DIFFUSE_MIN_VAL_ABS = 0.03  # below this a pixel is noise whatever the target is
DIFFUSE_CLIP_LEVEL = 250.0  # a pixel whose second-largest channel reaches this has lost its hue
COLOUR_MIN_PIXELS = 6
COLOUR_MIN_STROKE_PX = 2.0
EMISSIVE_ARCHETYPES = frozenset({"beam", "emissive_light"})
EMISSIVE_MIN_SAT = 0.06
# visibility
VIS_WEBER_MIN = 0.06
VIS_DE00_MIN = 10.0
VIS_RING_PX = 12
VIS_GAP_PX = 3
VIS_MIN_FRAC = 0.95
WEBER_FLOOR = 0.02
# Thin answer marks (plan presentation.mark, or an answer-bearing decal ring/line): legible at
# viewing scale against both sides (``mark_visibility``). Calibrated on G-219/00003's production
# frame 119 at 1024 px -- see the interface doc section 6.
MARK_VIEW_PX = 256
MARK_VIEW_MIN_COVERAGE = 0.2
MARK_VIEW_MIN_CELLS = 6
MARK_VIEW_NEIGHBOUR_CELLS = (2, 6)
MARK_VIEW_MIN_NEIGHBOURS = 4
MARK_VIEW_NEIGHBOUR_PCT = 20.0
MARK_VIEW_DELTA_L = 8.0
MARK_VIEW_CHROMA_DE00 = 25.0
MARK_VIEW_MIN_DISTINCT = 0.5
# How much of its viewing cell a mark fills (0.44-0.75 for 1.0-8.6 px strokes on production
# 1024 px renders). Reported, never corrected for: see ``mark_visibility``.
# The bench item's own ground truth is the floor. The same test is run on the source clip
# (``state.source``) with the identity homography -- the state is in the abstract's own pixel
# coordinates -- over the same frames, and the render only has to read on as large a share of
# them as the reference does, never more than VIS_MIN_FRAC. Because both arms go through the
# same downsample, the dilution a thin stroke suffers is common to them and cancels.
# G-140/00000's t2 triangle rim reads 0.01 in the abstract, so its render is not held to a bar
# it was never a twin of; G-136/00000's answer rings read 0.88-0.96 there, so their renders
# still have to. No reference (no source clip on disk) keeps the absolute bar.
MARK_DECAL_ARCHETYPES = frozenset({"decal_paint", "decal_print"})
MARK_SHAPE_CLASSES = frozenset({"ring", "line", "polyline", "curve", "arrow"})
# stability
STAB_P95_MAX = 0.02
STAB_BLOCK = 16
STAB_DILATE_PX = 16.0
STAB_DILATE_DIAG_FRAC = 0.04
STAB_FINE_MIN_FRAC = 0.02
# soft metrics
FLAT_BLOCK = 16
FLAT_EPS = 2.0
SAMPLE_FRAMES = 24
LAYER_MIN_SAMPLES = 4

HARD_GATES = (
    "format",
    "technical",
    "placement",
    "presence",
    "silhouette",
    "colour",
    "visibility",
    "stability",
)
# v2 records (SPEC §4.1) add ``embodiment`` (model: bindings, object vs footprint channel) and
# ``asset_provenance`` (licence / sha / attribution, no pixels); ``silhouette`` stays for v1
# layers and ``proc:`` solids. A v1-plan record keeps HARD_GATES exactly.
HARD_GATES_V2 = (
    "format",
    "technical",
    "placement",
    "presence",
    "silhouette",
    "embodiment",
    "colour",
    "visibility",
    "stability",
    "asset_provenance",
)


# v3 (GATE-ADAPTATION §1): the ANSWER gate. Every mark here is read off geometry, the ID pass,
# the material pass or the albedo AOV -- never off beauty pixels -- and only these can veto.
HARD_GATES_V3 = (
    "format",
    "technical",
    "placement",
    "presence",
    "embodiment",
    "identity",
    "colour",
    "asset_provenance",
)
# The APPEARANCE report: measured and ranked on, never a veto. ``colour`` here is the decorative
# subset (``colour_rule: free``, and ``keep_hue`` on a layer the answer does not depend on);
# ``colour_video`` is the beauty-pixel read of the answer colour, kept as the lighting
# attribution now that the albedo AOV carries the gated value.
APPEARANCE_MARKS = (
    "visibility",
    "silhouette",
    "colour_decorative",
    "colour_video",
    "stability",
)
# identity (§2.6): one 8-connected ID region per gated pass, holding this share of the layer's
# pixels, on this share of its measured frames.
IDENTITY_MAIN_FRAC = 1.0 - PARTIAL_BAD_MAX_FRAC
IDENTITY_MIN_FRAC = 1.0 - PARTIAL_BAD_MAX_FRAC


def p_required(target: float, marks: int) -> float:
    """Per-mark clearing rate a candidate needs to pass at ``target`` with ``marks`` marks.

    ``aggregate`` FAILs a gate if ANY layer fails and ``verdict`` is PASS only if every gate
    passes, so a candidate's pass probability is the PRODUCT over its marks and the bar each
    mark must clear is ``target ** (1 / marks)`` (GATE-ADAPTATION §4). The campaign's median
    candidate carries 36 measured marks, which puts the bar at 0.9938 for a 0.80 target -- above
    every per-mark rate measured over the shipped corpus except ``presence``. Compute this
    BEFORE commissioning a render pass, not after.
    """
    marks = max(int(marks), 1)
    return float(target ** (1.0 / marks))


def hard_gates_for(record: dict[str, Any]) -> tuple[str, ...]:
    """The hard-gate names a gate record carries (by its schema; v1/v2 records keep their list)."""
    schema = str(record.get("schema", ""))
    if schema == SCHEMA:
        return HARD_GATES_V3
    if schema == SCHEMA_V2:
        return HARD_GATES_V2
    return HARD_GATES


def appearance_marks_for(record: dict[str, Any]) -> tuple[str, ...]:
    """The appearance-report mark names a record carries (empty before v3)."""
    if str(record.get("schema", "")) == SCHEMA:
        return tuple(k for k in APPEARANCE_MARKS if k in (record.get("appearance") or {}))
    return ()


# Plan statuses the generic engine renders (``engine_geometry.plan_refusal`` is the authority;
# this is its fallback): anything else, a missing status included, gets ``not_rendered``.
RENDERABLE_PLAN_STATUSES = frozenset({"ready"})
PLAN_SCHEMA = "bench500-plan/v1"
# render.json statuses by which an engine declares it did not render the plan.
NOT_RENDERED_RENDER_STATUSES = frozenset(
    {"refused", "not_rendered", "needs_plugin", "blocked", "blocked_roundtrip", "skipped"}
)
NOT_RENDERED = "not_rendered"
SOFT_KEYS = (
    "flatness",
    "ground_texture_energy",
    "saturation_p90",
    "dressing_count",
    "render_seconds",
)


class GateInputError(RuntimeError):
    """Raised when a required gate input (state, plan) is missing or malformed."""


# --------------------------------------------------------------------------------------------
# colour science
# --------------------------------------------------------------------------------------------


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    """Decode sRGB (0..255) to linear light (0..1).

    Args:
        rgb: Array of sRGB values in 0..255.

    Returns:
        Linear-light values in 0..1, float64.
    """
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert sRGB (0..255, last axis RGB) to CIE L*a*b* under D65.

    Args:
        rgb: Array ``(..., 3)`` in RGB channel order.

    Returns:
        Array ``(..., 3)`` of L*, a*, b*.
    """
    lin = srgb_to_linear(rgb)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    eps, kappa = 216.0 / 24389.0, 24389.0 / 27.0
    f = np.where(xyz > eps, np.cbrt(xyz), (kappa * xyz + 16.0) / 116.0)
    return np.stack(
        [
            116.0 * f[..., 1] - 16.0,
            500.0 * (f[..., 0] - f[..., 1]),
            200.0 * (f[..., 1] - f[..., 2]),
        ],
        axis=-1,
    )


def delta_e00(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """CIEDE2000 colour difference (kL = kC = kH = 1).

    Args:
        lab1: Array ``(..., 3)`` of L*a*b*.
        lab2: Array ``(..., 3)`` of L*a*b*, broadcastable against ``lab1``.

    Returns:
        ΔE00 with the broadcast leading shape.
    """
    lab1 = np.asarray(lab1, dtype=np.float64)
    lab2 = np.asarray(lab2, dtype=np.float64)
    l1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    l2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]
    c1 = np.hypot(a1, b1)
    c2 = np.hypot(a2, b2)
    cbar7 = ((c1 + c2) / 2.0) ** 7
    g = 0.5 * (1.0 - np.sqrt(cbar7 / (cbar7 + 25.0**7)))
    a1p, a2p = (1.0 + g) * a1, (1.0 + g) * a2
    c1p, c2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360.0
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360.0
    zero = (c1p * c2p) == 0
    dlp = l2 - l1
    dcp = c2p - c1p
    dh = h2p - h1p
    dh = np.where(dh > 180.0, dh - 360.0, np.where(dh < -180.0, dh + 360.0, dh))
    dh = np.where(zero, 0.0, dh)
    dhp = 2.0 * np.sqrt(c1p * c2p) * np.sin(np.radians(dh / 2.0))
    lbar = (l1 + l2) / 2.0
    cbarp = (c1p + c2p) / 2.0
    hsum = h1p + h2p
    hbar = np.where(
        np.abs(h1p - h2p) <= 180.0,
        hsum / 2.0,
        np.where(hsum < 360.0, (hsum + 360.0) / 2.0, (hsum - 360.0) / 2.0),
    )
    hbar = np.where(zero, hsum, hbar)
    t = (
        1.0
        - 0.17 * np.cos(np.radians(hbar - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * hbar))
        + 0.32 * np.cos(np.radians(3.0 * hbar + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * hbar - 63.0))
    )
    dtheta = 30.0 * np.exp(-(((hbar - 275.0) / 25.0) ** 2))
    cbarp7 = cbarp**7
    rc = 2.0 * np.sqrt(cbarp7 / (cbarp7 + 25.0**7))
    sl = 1.0 + 0.015 * (lbar - 50.0) ** 2 / np.sqrt(20.0 + (lbar - 50.0) ** 2)
    sc = 1.0 + 0.045 * cbarp
    sh = 1.0 + 0.015 * cbarp * t
    rt = -np.sin(np.radians(2.0 * dtheta)) * rc
    return np.sqrt(
        (dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp / sh) ** 2 + rt * (dcp / sc) * (dhp / sh)
    )


def rgb_to_hsv(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """HSV of sRGB values.

    Args:
        rgb: Array ``(..., 3)`` RGB in 0..255.

    Returns:
        ``(hue_deg, saturation, value)`` with hue in [0, 360) and s, v in [0, 1].
    """
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx = c.max(axis=-1)
    mn = c.min(axis=-1)
    d = mx - mn
    safe = np.where(d == 0, 1.0, d)
    h = np.where(
        mx == r,
        ((g - b) / safe) % 6.0,
        np.where(mx == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0),
    )
    h = np.where(d == 0, 0.0, h * 60.0) % 360.0
    s = np.where(mx == 0, 0.0, d / np.where(mx == 0, 1.0, mx))
    return h, s, mx


def diffuse_val_floor(target_val: float) -> float:
    """Value floor for the diffuse-colour filter, relative to the target's own value.

    A fixed floor throws away the whole object when the abstract colour is darker than it:
    G-174's mark is (21, 4, 30), chroma 16.4 (so ``keep_hue``, not the achromatic path) at
    V 0.118 -- under DIFFUSE_MIN_VAL -- so no rendered pixel could ever qualify and the layer
    FAILed with "no diffuse-colour pixels" by construction, in 10 of the 16 records that
    carried that note. Mirrors ``pastel_sat_floor``: half the target's value, never above the
    fixed floor and never below the level where hue is noise.

    Args:
        target_val: The abstract colour's HSV value, 0..1.

    Returns:
        Minimum value a pixel must reach to carry the object's hue.
    """
    return max(min(DIFFUSE_MIN_VAL, 0.5 * float(target_val)), DIFFUSE_MIN_VAL_ABS)


def pastel_sat_floor(target_sat: float) -> float:
    """Saturation floor of a ``keep_hue`` object's diffuse-colour pixels.

    ``DIFFUSE_MIN_SAT`` drops specular and grey pixels, but a pastel target is itself below it:
    G-240's (238, 178, 226) bed (S 0.25) renders at S 0.147 under AgX with its hue 0.9 deg off,
    and (200, 223, 204) (S 0.10) at S 0.053, 1.7 deg off — both read "no diffuse-colour pixels"
    or 45 deg on a few edge pixels. The floor follows the target: ``PASTEL_SAT_FRACTION`` of its
    saturation, clamped to ``[PASTEL_MIN_SAT, DIFFUSE_MIN_SAT]``.

    Args:
        target_sat: HSV saturation (0-1) of the layer's abstract colour.

    Returns:
        The minimum pixel saturation counted.
    """
    return float(min(DIFFUSE_MIN_SAT, max(PASTEL_MIN_SAT, PASTEL_SAT_FRACTION * target_sat)))


def hue_distance(a: float, b: float) -> float:
    """Circular distance between two hues in degrees."""
    d = abs(a - b) % 360.0
    return float(min(d, 360.0 - d))


def uncovered_centroid(
    own: np.ndarray, covers: Sequence[np.ndarray], origin: tuple[int, int] = (0, 0)
) -> tuple[float, float] | None:
    """Centroid ``(x, y)`` of the part of ``own`` no cover mask hides, or None if all hidden.

    Args:
        own: Boolean mask (a crop).
        covers: Boolean masks of the same shape, in any paint order.
        origin: ``(x0, y0)`` of the crop in the full frame.

    Returns:
        Full-frame index-convention centroid of the visible pixels.
    """
    visible = np.asarray(own, dtype=bool).copy()
    for cover in covers:
        visible &= ~np.asarray(cover, dtype=bool)
    ys, xs = np.nonzero(visible)
    if len(xs) == 0:
        return None
    return float(xs.mean()) + origin[0], float(ys.mean()) + origin[1]


def achromatic_core(pix: np.ndarray, target_rgb: Sequence[float]) -> np.ndarray:
    """The pixels of an achromatic mark that carry its own colour.

    A 3 px black glyph printed on a saturated yellow tile has no pixel free of the carrier: the
    pixel filter and the denoiser mix 10 % of the tile into its spine, and 10 % of a bright
    yellow is a Lab chroma above 20 on a near-black ink. The ink's colour lives in its darkest
    pixels (a light mark's in its lightest), just as a glow's lives in its bright pale ones; so a
    dark target (HSV V <= ACHROMATIC_CORE_DARK_V) is measured on the darker half of its object
    pixels by display luma, a light target (V >= ACHROMATIC_CORE_LIGHT_V) on the lighter half,
    and a mid grey on all of them. A mark rendered in a tinted ink is still caught: its darkest
    pixels carry the tint.

    Args:
        pix: ``(N, 3)`` object pixels, RGB 0-255.
        target_rgb: The layer's abstract colour.

    Returns:
        The selected pixels (never fewer than ``min(N, COLOUR_MIN_PIXELS)``).
    """
    pix = np.asarray(pix, dtype=np.float64).reshape(-1, 3)
    _, _, t_v = rgb_to_hsv(np.asarray(target_rgb, dtype=np.float64))
    if len(pix) <= COLOUR_MIN_PIXELS or ACHROMATIC_CORE_DARK_V < float(t_v) < (
        ACHROMATIC_CORE_LIGHT_V
    ):
        return pix
    luma = pix @ np.array([0.2126, 0.7152, 0.0722])
    order = np.argsort(luma, kind="stable")
    if float(t_v) >= ACHROMATIC_CORE_LIGHT_V:
        order = order[::-1]
    keep = max(COLOUR_MIN_PIXELS, int(math.ceil(len(pix) * ACHROMATIC_CORE_FRACTION)))
    return pix[order[:keep]]


_RGB_TO_YUV = np.array([[0.299, 0.587, 0.114], [-0.169, -0.331, 0.5], [0.5, -0.419, -0.081]])
_YUV_TO_RGB = np.linalg.inv(_RGB_TO_YUV)


def bleed_compensated(
    crop_rgb: np.ndarray, sel: np.ndarray, target_rgb: Sequence[float]
) -> np.ndarray:
    """A thin achromatic stroke's pixels with the chroma its neighbours bled into it removed.

    Video mixes chroma, not luma, across a 2 px sample (4:2:0), and the pixel filter mixes a
    further pixel, so a 3 px dark stroke beside a saturated neighbour reads that neighbour's
    chroma: O-39/00001's flag pole (27, 29, 26), presented 3 px, over the red goal disc read
    Lab chroma 23-26 in d1/d2 while its lossless core is 8-12. Each pixel's YUV chroma offset
    from the target is compared with the mean chroma offset of the ring pixels
    ``BLEED_RING_PX`` outside ``sel`` within ``BLEED_WINDOW_PX``; the component along that
    neighbour chroma, up to all of it, is explained as bleed and removed, the rest is kept
    (luma is untouched). A tinted ink is still caught unless its tint points the neighbour's
    way: a brown pole on grey keeps chroma 22, a purple one on red 31, a brown one on red
    drops to 18 (the limitation).

    Args:
        crop_rgb: ``(H, W, 3)`` RGB crop, 0-255.
        sel: ``(H, W)`` boolean stroke pixels (the measured set).
        target_rgb: The layer's abstract colour.

    Returns:
        ``(N, 3)`` RGB for the pixels of ``sel`` in row-major order.
    """
    rgb = np.asarray(crop_rgb, dtype=np.float64)
    yuv = rgb @ _RGB_TO_YUV.T
    mask = np.asarray(sel, dtype=np.uint8)
    ring_in, ring_out = BLEED_RING_PX
    near = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ring_in + 1,) * 2))
    far = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ring_out + 1,) * 2))
    ring = (far > 0) & (near == 0)
    rf = ring.astype(np.float64)
    win = (BLEED_WINDOW_PX, BLEED_WINDOW_PX)
    border = cv2.BORDER_CONSTANT
    count = cv2.boxFilter(rf, -1, win, normalize=False, borderType=border)
    sum_u = cv2.boxFilter(yuv[..., 1] * rf, -1, win, normalize=False, borderType=border)
    sum_v = cv2.boxFilter(yuv[..., 2] * rf, -1, win, normalize=False, borderType=border)
    t = np.asarray(target_rgb, dtype=np.float64) @ _RGB_TO_YUV.T
    ys, xs = np.nonzero(sel)
    c = count[ys, xs]
    has = c > 0
    nu = np.where(has, sum_u[ys, xs] / np.maximum(c, 1.0) - t[1], 0.0)
    nv = np.where(has, sum_v[ys, xs] / np.maximum(c, 1.0) - t[2], 0.0)
    pu, pv = yuv[ys, xs, 1] - t[1], yuv[ys, xs, 2] - t[2]
    n2 = nu * nu + nv * nv
    lam = np.clip(np.where(n2 > 1e-6, (pu * nu + pv * nv) / np.maximum(n2, 1e-6), 0.0), 0.0, 1.0)
    out = np.stack([yuv[ys, xs, 0], t[1] + pu - lam * nu, t[2] + pv - lam * nv], axis=1)
    return np.clip(out @ _YUV_TO_RGB.T, 0.0, 255.0)


def mark_visibility(
    frame_bgr: np.ndarray,
    mark: np.ndarray,
    support: np.ndarray | None = None,
    exclude: np.ndarray | None = None,
    view_px: int = MARK_VIEW_PX,
) -> dict[str, Any] | None:
    """Whether a thin answer mark reads at viewing scale against what lies on BOTH sides of it.

    The frame and the mark's projected state mask are area-downsampled to ``view_px`` on the
    long side (a 1024 frame viewed at 256, as a review sheet or a model input sees it). A cell
    the mark covers by at least MARK_VIEW_MIN_COVERAGE is compared with the nearest cell, in each
    of 8 directions and 2 to 6 cells away, that the mark's support does not touch; it is distinct
    when a LOW percentile (MARK_VIEW_NEIGHBOUR_PCT) of those lightness differences reaches
    MARK_VIEW_DELTA_L, or of those dE00 (chroma carried at half resolution)
    MARK_VIEW_CHROMA_DE00, so a stroke that matches the region
    on either side -- dark red on a dark pool, or hidden under the tile it crosses -- is not
    distinct, while the old ring-mean test averaged the tile's bright yellow with the dark
    ground and passed an invisible ring (G-219/00003 d1, Weber 0.55).

    Args:
        frame_bgr: The rendered frame (full resolution).
        mark: Boolean mask of the mark's state pixels projected into the frame.
        support: Pixels that belong to the mark as rendered (grown stroke, halo, merged arcs);
            defaults to ``mark``. Never used as a neighbour.
        exclude: Pixels whose abstract colour is the mark's own; never used as a neighbour.
        view_px: Long side of the viewing scale.

    Returns:
        ``{"distinct_fraction", "cells", "median_delta_l", "median_de00", "median_coverage"}``,
        or None when the mark covers fewer than MARK_VIEW_MIN_CELLS cells or no neighbour
        survives.
    """
    h, w = mark.shape
    scale = min(1.0, float(view_px) / float(max(h, w)))
    ws, hs = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    small = cv2.resize(frame_bgr, (ws, hs), interpolation=cv2.INTER_AREA)[..., ::-1]
    cover = cv2.resize(mark.astype(np.float32), (ws, hs), interpolation=cv2.INTER_AREA)
    sup_full = mark if support is None else (support | mark)
    sup = cv2.resize(sup_full.astype(np.float32), (ws, hs), interpolation=cv2.INTER_AREA) > 0
    sup = cv2.dilate(sup.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    blocked = sup.copy()
    if exclude is not None:
        ex = cv2.resize(exclude.astype(np.float32), (ws, hs), interpolation=cv2.INTER_AREA)
        blocked |= ex > 0.5
    ys, xs = np.nonzero(cover >= min(MARK_VIEW_MIN_COVERAGE, 0.5 * float(cover.max())))
    if len(ys) < MARK_VIEW_MIN_CELLS:
        return None
    lab = rgb_to_lab(small.reshape(-1, 3).astype(np.float64)).reshape(hs, ws, 3)
    # Chroma is carried at half the viewing resolution (as 4:2:0 video carries it): a thin line
    # that differs from its ground only in hue does not survive (G-219/00003 d1's 1.4 px red
    # ring on a dark pool: dE00 36 on the lossless probe, invisible in the encoded video).
    half = (max(1, ws // 2), max(1, hs // 2))
    for channel in (1, 2):
        lab[..., channel] = cv2.resize(
            cv2.resize(lab[..., channel], half, interpolation=cv2.INTER_AREA),
            (ws, hs),
            interpolation=cv2.INTER_LINEAR,
        )
    mark_lab = lab[ys, xs]
    light_cols, colour_cols = [], []
    r_min, r_max = MARK_VIEW_NEIGHBOUR_CELLS
    directions = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
    # The neighbour cells themselves (per mark cell and direction) feed the v2 body test's
    # median rule (SPEC §4.1: body-median vs neighbour-median); the v1 per-cell rule below
    # reads only the differences and is unchanged.
    neighbour_lab = np.full((len(ys), len(directions), 3), np.nan)
    for d, (dy, dx) in enumerate(directions):
        # Per direction, the nearest cell the mark's support does not cover, r_min..r_max away.
        light, colour = np.full(len(ys), np.nan), np.full(len(ys), np.nan)
        pending = np.ones(len(ys), dtype=bool)
        for radius in range(r_min, r_max + 1):
            ny, nx = ys + dy * radius, xs + dx * radius
            ok = pending & (ny >= 0) & (ny < hs) & (nx >= 0) & (nx < ws)
            idx = np.nonzero(ok)[0]
            idx = idx[~blocked[ny[idx], nx[idx]]]
            if len(idx):
                other = lab[ny[idx], nx[idx]]
                light[idx] = np.abs(mark_lab[idx, 0] - other[:, 0])
                colour[idx] = delta_e00(mark_lab[idx], other)
                neighbour_lab[idx, d] = other
                pending[idx] = False
            if not pending.any():
                break
        light_cols.append(light)
        colour_cols.append(colour)
    if not light_cols:
        return None
    light_d, colour_d = np.stack(light_cols, axis=1), np.stack(colour_cols, axis=1)
    valid = np.isfinite(light_d).sum(axis=1) >= MARK_VIEW_MIN_NEIGHBOURS
    if not valid.any():
        return None
    cell_light = np.nanpercentile(light_d[valid], MARK_VIEW_NEIGHBOUR_PCT, axis=1)
    cell_colour = np.nanpercentile(colour_d[valid], MARK_VIEW_NEIGHBOUR_PCT, axis=1)
    # The differences are NOT divided by the cell's coverage. A sub-cell stroke only fills part
    # of its viewing cell, so every difference is scaled by that coverage -- but MARK_VIEW_DELTA_L
    # and MARK_VIEW_CHROMA_DE00 were calibrated on diluted measurements, and undoing the dilution
    # without re-deriving both bars passes the ``faint_mark`` control (a 1024 px real render:
    # dE00 over the 25 bar once the ring's 0.44 coverage is given back, FAIL -> PASS). The
    # dilution is common to the render and the abstract reference measured beside it, so the
    # reference comparison cancels it instead. ``median_coverage`` is reported as evidence.
    distinct = (cell_light >= MARK_VIEW_DELTA_L) | (cell_colour >= MARK_VIEW_CHROMA_DE00)
    body_lab = np.median(mark_lab[valid], axis=0)
    found = neighbour_lab[valid].reshape(-1, 3)
    found = found[np.isfinite(found).all(axis=1)]
    neigh_lab = np.median(found, axis=0) if len(found) else body_lab
    return {
        "distinct_fraction": float(np.mean(distinct)),
        "cells": int(valid.sum()),
        "median_delta_l": float(np.median(cell_light)),
        "median_de00": float(np.median(cell_colour)),
        "median_coverage": float(np.median(cover[ys, xs][valid])),
        # v2 body test (median rule): the body's median colour against its neighbours' median.
        "body_median_lab": [float(v) for v in body_lab],
        "neighbour_median_lab": [float(v) for v in neigh_lab],
        "median_rule_delta_l": float(abs(body_lab[0] - neigh_lab[0])),
        "median_rule_de00": float(delta_e00(body_lab, neigh_lab)),
    }


def display_luma(frame_bgr: np.ndarray) -> np.ndarray:
    """Rec.709 luma of an sRGB-encoded BGR frame, 0..1, float32."""
    f = frame_bgr.astype(np.float32)
    return (0.0722 * f[..., 0] + 0.7152 * f[..., 1] + 0.2126 * f[..., 2]) / 255.0


# --------------------------------------------------------------------------------------------
# camera and plane geometry
# --------------------------------------------------------------------------------------------


def _intrinsics(cam: dict[str, Any], width: int, height: int) -> tuple[float, float, float, float]:
    """Index-convention intrinsics ``(fx, fy, cx, cy)`` from ``K`` or Blender lens parameters.

    ``K`` is taken as written (OpenCV, pixel centre at the integer). Lens parameters follow
    Blender: the sensor spans the larger frame side under ``AUTO``; the principal point sits
    at ``W / 2 - 0.5`` plus the shift.
    """
    k = cam.get("K")
    if k is None and isinstance(cam.get("intrinsics"), dict):
        k = cam["intrinsics"].get("K")
        if k is None and "fx" in cam["intrinsics"]:
            intr = cam["intrinsics"]
            return float(intr["fx"]), float(intr["fy"]), float(intr["cx"]), float(intr["cy"])
    if k is not None:
        km = np.asarray(k, dtype=np.float64).reshape(3, 3)
        return float(km[0, 0]), float(km[1, 1]), float(km[0, 2]), float(km[1, 2])
    lens = cam.get("lens_mm", cam.get("focal_mm", cam.get("lens")))
    if lens is None:
        raise GateInputError("render.json camera has neither P, K nor lens_mm/focal_mm")
    sensor_w = float(
        cam.get("sensor_width_mm", cam.get("sensor_mm", cam.get("sensor_width", 36.0)))
    )
    sensor_h = float(
        cam.get("sensor_height_mm", cam.get("sensor_mm", cam.get("sensor_height", 24.0)))
    )
    fit = str(cam.get("sensor_fit", "AUTO")).upper()
    if fit == "HORIZONTAL":
        span, sensor = width, sensor_w
    elif fit == "VERTICAL":
        span, sensor = height, sensor_h
    else:
        span, sensor = max(width, height), sensor_w
    f = float(lens) / sensor * span
    cx = width / 2.0 - PIXEL_CENTRE - float(cam.get("shift_x", 0.0)) * span
    cy = height / 2.0 - PIXEL_CENTRE + float(cam.get("shift_y", 0.0)) * span
    return f, f, cx, cy


def projection_matrix(
    render: dict[str, Any], width: int, height: int
) -> tuple[np.ndarray, np.ndarray | None]:
    """World → pixel projection from ``render.json`` (index convention, origin top-left).

    Accepted camera encodings under ``camera``, in order of preference:

    1. ``P_world_to_pixel`` / ``world_to_pixel`` / ``P`` — 3×4.
    2. ``K`` + ``R_world_to_cam_opencv`` + ``t_world_to_cam_opencv`` (OpenCV axes).
    3. ``blender_matrix_world`` / ``matrix_world`` (or top-level ``camera_matrix_world``) — 4×4
       Blender camera-to-world, looking along local −Z with +Y up — with ``K`` or Blender lens
       parameters (``lens_mm``/``focal_mm``, ``sensor_width_mm``/``sensor_mm``, ``sensor_fit``,
       ``shift_x``, ``shift_y``), or ``type: ORTHO`` with ``ortho_scale``.

    The camera position comes from ``centre_world``, the Blender matrix, or ``-Rᵀt``.

    Args:
        render: Parsed ``render.json``.
        width: Render width in pixels.
        height: Render height in pixels.

    Returns:
        ``(P, camera_position)`` with ``P`` 3×4 and position a 3-vector or None.

    Raises:
        GateInputError: When no usable camera description is present.
    """
    cam = render.get("camera") or {}
    mw = cam.get("blender_matrix_world", cam.get("matrix_world", render.get("camera_matrix_world")))
    position = None
    if cam.get("centre_world") is not None:
        position = np.asarray(cam["centre_world"], dtype=np.float64).reshape(3)
    if mw is not None:
        mw = np.asarray(mw, dtype=np.float64).reshape(4, 4)
        position = mw[:3, 3].copy() if position is None else position
    rot, trans = cam.get("R_world_to_cam_opencv"), cam.get("t_world_to_cam_opencv")
    if rot is not None and trans is not None:
        rot = np.asarray(rot, dtype=np.float64).reshape(3, 3)
        trans = np.asarray(trans, dtype=np.float64).reshape(3)
        position = -rot.T @ trans if position is None else position
    for key in ("P_world_to_pixel", "world_to_pixel", "P"):
        if cam.get(key) is not None:
            return np.asarray(cam[key], dtype=np.float64).reshape(3, 4), position
    if rot is not None and trans is not None:
        fx, fy, cx, cy = _intrinsics(cam, width, height)
        k = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]])
        return k @ np.concatenate([rot, trans[:, None]], axis=1), position
    if mw is None:
        raise GateInputError("render.json camera lacks P_world_to_pixel, R/t and matrix_world")
    w2c = np.linalg.inv(mw)
    if str(cam.get("type", "PERSP")).upper() == "ORTHO":
        fit = str(cam.get("sensor_fit", "AUTO")).upper()
        span = width if fit == "HORIZONTAL" else height if fit == "VERTICAL" else max(width, height)
        s = span / float(cam["ortho_scale"])
        cx = width / 2.0 - PIXEL_CENTRE - float(cam.get("shift_x", 0.0)) * span
        cy = height / 2.0 - PIXEL_CENTRE + float(cam.get("shift_y", 0.0)) * span
        m = np.array([[s, 0, 0, cx], [0, -s, 0, cy], [0, 0, 0, 1.0]])
        return m @ w2c, position
    fx, fy, cx, cy = _intrinsics(cam, width, height)
    m = np.array([[fx, 0, -cx, 0], [0, -fy, -cy, 0], [0, 0, -1.0, 0]])
    return m @ w2c, position


def ray_compensation(render: dict[str, Any]) -> bool:
    """Whether raised geometry was slid onto the camera ray through its footprint.

    An explicit ``ray_compensated`` flag (top level, ``camera`` or ``geometry``) wins; otherwise
    renders written by ``blender_engine.py`` (schema ``bench500-render/v1``) are compensated by
    construction, and anything else is assumed not to be.
    """
    for holder in (render, render.get("camera") or {}, render.get("geometry") or {}):
        if isinstance(holder, dict) and "ray_compensated" in holder:
            return bool(holder["ray_compensated"])
    return str(render.get("schema", "")) == "bench500-render/v1"


def plane_homography(
    projection: np.ndarray,
    view: str,
    width: int,
    height: int,
    offset: float,
    world_side: float = WORLD_SIDE,
) -> np.ndarray:
    """Homography from state pixels ``(u, v)`` to render pixels on an offset plane.

    Both sides use the OpenCV index convention (pixel centre at the integer), so the plane
    point of ``(u, v)`` is ``a = (u + 0.5 - W/2)·k``, ``b = (H/2 - v - 0.5)·k`` (interface doc
    §5). ``top_down`` maps ``(a, b, n)`` to world ``(a, b, n)``; ``side`` to ``(a, -n, b)``.
    ``offset`` is ``n``, positive toward the camera.

    Args:
        projection: 3×4 world → pixel matrix.
        view: ``top_down`` or ``side``.
        width: Abstract (= render) width.
        height: Abstract height.
        offset: Offset along the plane normal in world units (toward the camera).
        world_side: World extent of the larger abstract side.

    Returns:
        3×3 homography.
    """
    k = world_side / max(width, height)
    a_row = [k, 0.0, (PIXEL_CENTRE - width / 2.0) * k]
    b_row = [0.0, -k, (height / 2.0 - PIXEL_CENTRE) * k]
    n_row = [0.0, 0.0, offset]
    if view == "side":
        rows = [a_row, [-x for x in n_row], b_row]
    else:
        rows = [a_row, b_row, n_row]
    return projection @ np.array(rows + [[0.0, 0.0, 1.0]])


def apply_homography(h: np.ndarray, u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Apply a homography to point arrays."""
    pts = np.stack([np.asarray(u, float), np.asarray(v, float), np.ones_like(np.asarray(u, float))])
    out = h @ pts
    return out[0] / out[2], out[1] / out[2]


def area_scale(h: np.ndarray, u: float, v: float) -> float:
    """Local area magnification of a homography at ``(u, v)``."""
    x, y = apply_homography(h, np.array([u, u + 1.0, u]), np.array([v, v, v + 1.0]))
    return float(abs((x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])))


# --------------------------------------------------------------------------------------------
# inputs
# --------------------------------------------------------------------------------------------


@dataclass
class IdPass:
    """Object-index pass summary written by the engine (interface doc §5)."""

    pass_index: np.ndarray
    count: np.ndarray
    centroid: np.ndarray
    bbox: np.ndarray
    height: int
    width: int
    hq: int
    wq: int
    mask_q: np.ndarray | None = None
    labels_q: np.ndarray | None = None
    _col: dict[int, int] = field(default_factory=dict)

    @property
    def frames(self) -> int:
        """Number of frames in the pass."""
        return int(self.count.shape[0])

    def column(self, pass_index: int) -> int | None:
        """Column of a pass index, or None when it was not recorded."""
        if not self._col:
            self._col = {int(p): i for i, p in enumerate(self.pass_index.tolist())}
        return self._col.get(int(pass_index))

    def mask(self, f: int, col: int) -> np.ndarray:
        """Quarter-resolution boolean mask of one pass at one frame."""
        if f >= self.frames:
            return np.zeros((self.hq, self.wq), dtype=bool)
        if self.mask_q is not None:
            return np.unpackbits(self.mask_q[f, col], axis=-1, count=self.wq).astype(bool)
        assert self.labels_q is not None
        return self.labels_q[f] == int(self.pass_index[col])

    def union(self, f: int, cols: Sequence[int] | None = None) -> np.ndarray:
        """Quarter-resolution union of several passes (all when ``cols`` is None)."""
        if f >= self.frames:
            return np.zeros((self.hq, self.wq), dtype=bool)
        if self.mask_q is not None:
            packed = self.mask_q[f] if cols is None else self.mask_q[f, list(cols)]
            if packed.shape[0] == 0:
                return np.zeros((self.hq, self.wq), dtype=bool)
            merged = np.bitwise_or.reduce(packed, axis=0)
            return np.unpackbits(merged, axis=-1, count=self.wq).astype(bool)
        assert self.labels_q is not None
        if cols is None:
            return self.labels_q[f] > 0
        ids = [int(self.pass_index[c]) for c in cols]
        return np.isin(self.labels_q[f], ids)

    def changed_columns(self, f: int) -> list[int]:
        """Passes whose quarter mask differs between frame ``f - 1`` and ``f``."""
        if f <= 0 or f >= self.frames:
            return []
        if self.mask_q is not None:
            diff = np.any(self.mask_q[f] != self.mask_q[f - 1], axis=(1, 2))
            return [int(i) for i in np.nonzero(diff)[0]]
        assert self.labels_q is not None
        changed = self.labels_q[f] != self.labels_q[f - 1]
        ids = np.union1d(self.labels_q[f][changed], self.labels_q[f - 1][changed])
        return [c for c in (self.column(int(i)) for i in ids if i > 0) if c is not None]


def load_idpass(path: Path) -> IdPass:
    """Load ``idpass.npz``.

    Canonical keys: ``pass_index (P,)``, ``count (T,P)``, ``centroid (T,P,2)``, ``bbox (T,P,4)``,
    ``mask_q (T,P,Hq,ceil(Wq/8))`` packed along the last axis, ``shape [H,W,Hq,Wq]``. A
    ``labels_q (T,Hq,Wq)`` label map may replace ``mask_q``; missing ``count``/``centroid``/
    ``bbox`` are derived from the quarter masks.

    Args:
        path: Path to ``idpass.npz``.

    Returns:
        The loaded pass.
    """
    with np.load(path) as z:
        keys = set(z.files)
        pass_index = z["pass_index"].astype(np.int64).reshape(-1)
        if "shape" in keys:
            shape = [int(x) for x in z["shape"].reshape(-1)]
            height, width = shape[0], shape[1]
            hq = shape[2] if len(shape) > 2 else math.ceil(height / QUARTER)
            wq = shape[3] if len(shape) > 3 else math.ceil(width / QUARTER)
        else:
            height, width = int(z["height"]), int(z["width"])
            if "mask_q_shape" in keys:
                hq, wq = (int(x) for x in z["mask_q_shape"].reshape(-1)[:2])
            else:
                hq, wq = math.ceil(height / QUARTER), math.ceil(width / QUARTER)
        mask_q = z["mask_q"] if "mask_q" in keys else None
        labels_q = z["labels_q"] if "labels_q" in keys else None
        count = z["count"].astype(np.int64) if "count" in keys else None
        centroid = z["centroid"].astype(np.float64) if "centroid" in keys else None
        bbox = z["bbox"].astype(np.int64) if "bbox" in keys else None
        rows = z["frames"].astype(np.int64).reshape(-1) if "frames" in keys else None
    if rows is not None and not np.array_equal(rows, np.arange(len(rows))):
        # A partial render stores only some clip frames: spread its rows onto the clip axis and
        # leave the frames that were never rendered empty (absent).
        t = int(rows.max()) + 1

        def spread(arr: np.ndarray | None, fill: float) -> np.ndarray | None:
            if arr is None:
                return None
            out = np.full((t,) + arr.shape[1:], fill, dtype=arr.dtype)
            out[rows] = arr
            return out

        mask_q, labels_q = spread(mask_q, 0), spread(labels_q, 0)
        count, bbox = spread(count, 0), spread(bbox, -1)
        centroid = spread(centroid, np.nan)
    if mask_q is None and labels_q is None:
        raise GateInputError(f"{path} has neither mask_q nor labels_q")
    frames = int(mask_q.shape[0] if mask_q is not None else labels_q.shape[0])  # type: ignore[union-attr]
    p = len(pass_index)
    # Placeholder statistics sized to the clip so mask() works while deriving the real ones.
    idp = IdPass(
        pass_index,
        np.ones((frames, p), dtype=np.int64),
        np.zeros((frames, p, 2)),
        np.zeros((frames, p, 4), dtype=np.int64),
        height,
        width,
        hq,
        wq,
        mask_q,
        labels_q,
    )
    if count is None or centroid is None or bbox is None:
        d_count = np.zeros((frames, p), dtype=np.int64)
        d_cent = np.full((frames, p, 2), np.nan)
        d_bbox = np.full((frames, p, 4), -1, dtype=np.int64)
        for f in range(frames):
            for c in range(p):
                m = idp.mask(f, c)
                ys, xs = np.nonzero(m)
                if len(xs):
                    d_count[f, c] = len(xs) * QUARTER * QUARTER
                    d_cent[f, c] = [quarter_to_full(xs.mean()), quarter_to_full(ys.mean())]
                    d_bbox[f, c] = [
                        xs.min() * QUARTER,
                        ys.min() * QUARTER,
                        (xs.max() + 1) * QUARTER - 1,
                        (ys.max() + 1) * QUARTER - 1,
                    ]
        count = d_count if count is None else count
        centroid = d_cent if centroid is None else centroid
        bbox = d_bbox if bbox is None else bbox
    idp.count, idp.centroid, idp.bbox = count, centroid, bbox
    return idp


@dataclass
class StateLayer:
    """One state layer resampled onto the clip's frame axis."""

    id: str
    kind: str
    rgb: tuple[int, int, int]
    shape_class: str
    mask_key: str | None
    thickness_px: float | None
    present: np.ndarray
    cx: np.ndarray
    cy: np.ndarray
    area: np.ndarray
    frame_rgb: np.ndarray
    entries: dict[int, dict[str, Any]]
    birth: int
    frame_order: list[int]


def _polygon_centroid(polygons: Sequence[Sequence[Sequence[float]]]) -> tuple[float, float, float]:
    """Area-weighted centroid and area of a set of outer polygons."""
    total, sx, sy = 0.0, 0.0, 0.0
    for poly in polygons:
        pts = np.asarray(poly, dtype=np.float64)
        if len(pts) < 3:
            continue
        x, y = pts[:, 0], pts[:, 1]
        xn, yn = np.roll(x, -1), np.roll(y, -1)
        cross = x * yn - xn * y
        a = cross.sum() / 2.0
        if abs(a) < 1e-9:
            continue
        sx += ((x + xn) * cross).sum() / 6.0
        sy += ((y + yn) * cross).sum() / 6.0
        total += a
    if abs(total) < 1e-9:
        return float("nan"), float("nan"), 0.0
    return sx / total, sy / total, abs(total)


class StateMasks:
    """Lazy reader for ``masks.npz`` (bit-packed along the last axis)."""

    def __init__(self, path: Path | None, width: int, height: int, frames: int) -> None:
        """Open the archive if it exists.

        Args:
            path: ``masks.npz`` path or None.
            width: Abstract width.
            height: Abstract height.
            frames: Clip frame count.
        """
        self.width, self.height, self.frames = width, height, frames
        self._npz = np.load(path) if path is not None and path.exists() else None
        self._cache: dict[str, np.ndarray] = {}

    def _array(self, key: str) -> np.ndarray | None:
        if self._npz is None or key not in self._npz.files:
            return None
        if key not in self._cache:
            self._cache[key] = self._npz[key]
        return self._cache[key]

    def frame(self, layer: StateLayer, f: int) -> np.ndarray | None:
        """Full-resolution boolean mask of a layer at a clip frame, or None if unavailable."""
        if layer.mask_key is None:
            return None
        arr = self._array(layer.mask_key)
        if arr is None:
            return None
        n = arr.shape[0] if arr.ndim == 3 else 1
        if arr.ndim == 2 or n == 1:
            idx = 0
        elif n == self.frames:
            idx = f
        elif n == len(layer.frame_order) and f in layer.entries:
            idx = layer.frame_order.index(f)
        elif 0 <= f - layer.birth < n:
            idx = f - layer.birth
        else:
            return None
        packed = arr if arr.ndim == 2 else arr[idx]
        if packed.shape[-1] == self.width and self.width != math.ceil(self.width / 8):
            return packed.astype(bool)
        return np.unpackbits(packed, axis=-1, count=self.width).astype(bool)

    def close(self) -> None:
        """Close the archive."""
        if self._npz is not None:
            self._npz.close()


def build_state_layers(state: dict[str, Any], masks: StateMasks) -> dict[str, StateLayer]:
    """Resample every static layer and track onto the clip frame axis.

    Args:
        state: Parsed ``state.json``.
        masks: Mask reader, used for static centroids.

    Returns:
        Layers by id.
    """
    frames = int(state["frames"])
    out: dict[str, StateLayer] = {}
    for layer in state.get("static_layers", []):
        rgb = tuple(int(c) for c in layer.get("rgb", (0, 0, 0)))
        stub = StateLayer(
            id=layer["id"],
            kind="static",
            rgb=rgb,  # type: ignore[arg-type]
            shape_class=layer.get("shape_class", "region"),
            mask_key=layer.get("mask_key"),
            thickness_px=layer.get("thickness_px"),
            present=np.ones(frames, dtype=bool),
            cx=np.zeros(frames),
            cy=np.zeros(frames),
            area=np.zeros(frames),
            frame_rgb=np.tile(np.array(rgb, dtype=np.float64), (frames, 1)),
            entries={},
            birth=0,
            frame_order=[],
        )
        m = masks.frame(stub, 0)
        if m is not None and m.any():
            ys, xs = np.nonzero(m)
            cx, cy, area = float(xs.mean()), float(ys.mean()), float(len(xs))
        else:
            cx, cy, area = _polygon_centroid(layer.get("polygons", []))
            if not np.isfinite(cx) and layer.get("bbox"):
                x0, y0, x1, y1 = layer["bbox"]
                cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            area = float(layer.get("area", area))
        stub.cx[:], stub.cy[:], stub.area[:] = cx, cy, area
        out[stub.id] = stub
    for track in state.get("tracks", []):
        rgb = tuple(int(c) for c in track.get("rgb", (0, 0, 0)))
        present = np.zeros(frames, dtype=bool)
        cx, cy, area = np.full(frames, np.nan), np.full(frames, np.nan), np.zeros(frames)
        frame_rgb = np.tile(np.array(rgb, dtype=np.float64), (frames, 1))
        entries: dict[int, dict[str, Any]] = {}
        order: list[int] = []
        for e in track.get("frames", []):
            f = int(e["f"])
            if not 0 <= f < frames:
                continue
            order.append(f)
            entries[f] = e
            a = float(e.get("area", 1.0))
            if a <= 0:
                continue
            present[f] = True
            cx[f], cy[f], area[f] = float(e["cx"]), float(e["cy"]), a
            if e.get("rgb") is not None:
                frame_rgb[f] = e["rgb"]
        out[track["id"]] = StateLayer(
            id=track["id"],
            kind="track",
            rgb=rgb,  # type: ignore[arg-type]
            shape_class=track.get("shape_class", "region"),
            mask_key=track.get("mask_key"),
            thickness_px=track.get("thickness_px"),
            present=present,
            cx=cx,
            cy=cy,
            area=area,
            frame_rgb=frame_rgb,
            entries=entries,
            birth=int(track.get("birth", 0)),
            frame_order=order,
        )
    return out


def rasterise_polygons(
    polygons: Sequence[Sequence[Sequence[float]]], width: int, height: int
) -> np.ndarray:
    """Fill polygons into a boolean mask (fallback when ``masks.npz`` lacks a layer)."""
    canvas = np.zeros((height, width), dtype=np.uint8)
    pts = [
        np.round(np.asarray(p, dtype=np.float64)).astype(np.int32) for p in polygons if len(p) >= 3
    ]
    if pts:
        cv2.fillPoly(canvas, pts, 1)
    return canvas.astype(bool)


def state_mask(
    layer: StateLayer, f: int, masks: StateMasks, state_json_layer: dict[str, Any]
) -> np.ndarray | None:
    """State mask of a layer at frame ``f``, from ``masks.npz`` or its polygons."""
    m = masks.frame(layer, f)
    if m is not None:
        return m
    if layer.kind == "static":
        polys = state_json_layer.get("polygons", [])
    else:
        polys = (
            [layer.entries[f]["polygon"]]
            if f in layer.entries and layer.entries[f].get("polygon")
            else []
        )
    if not polys:
        return None
    return rasterise_polygons(polys, masks.width, masks.height)


@dataclass
class GatedLayer:
    """A plan binding selected for the hard gates."""

    binding: dict[str, Any]
    layer: StateLayer
    raw: dict[str, Any]
    col: int | None
    answer_bearing: bool
    source: str

    @property
    def id(self) -> str:
        """Layer id."""
        return self.layer.id

    built_archetype: str | None = None
    # real-v2 (SPEC §4): set by ``gate_real.prepare_layers`` on the v2 path only.
    build: str = "v1"  # v1 | proc | model
    build_name: str = ""  # proc key or model asset id
    kind: str = ""  # solid | flat_item | mark | light | fluid | emissive_device | structure
    body_test: bool = False  # D16: tall solid -> shadow-excluded body visibility test
    footprint_world: float = 0.0
    descriptor: dict[str, Any] | None = None
    declared: dict[str, Any] | None = None
    geom_col: int | None = None
    footprint_pass: IdPass | None = None  # the footprint channel (model: bindings)
    model_entry: dict[str, Any] | None = None
    expected: dict[str, Any] = field(default_factory=dict)
    frames_read: list[int] = field(default_factory=list)

    @property
    def archetype(self) -> str:
        """Archetype actually built (``render.json`` bindings), else the planned one."""
        return self.built_archetype or str(self.binding.get("archetype", ""))

    @property
    def colour_rule(self) -> str:
        """Colour rule (``keep_exact``/``keep_hue``/``free``)."""
        return str(self.binding.get("colour_rule", "free"))


def resolve_gated_layers(
    plan: dict[str, Any],
    card: dict[str, Any] | None,
    layers: dict[str, StateLayer],
    raw_layers: dict[str, dict[str, Any]],
    idpass: IdPass | None,
) -> tuple[list[GatedLayer], str]:
    """Choose the bindings the hard gates run on.

    Bindings that are not built (``build: false``), absorbed into another object
    (``absorbed_by`` set) or have no ID pass are never gated. ``answer_bearing`` is read from
    the plan binding when present, else from the card element. Only when a binding's flag is
    unknown in both places does a fallback apply: among those unknown bindings, the
    ``keep_exact``/``keep_hue`` ones are gated, and if none of those exist, all of them. A
    binding explicitly marked ``answer_bearing: false`` (an unbound static decal, say) is never
    gated by a fallback; a plan that marks every binding false gates nothing
    (``no_answer_bearing``) and so fails every per-layer gate but ``colour``.

    Args:
        plan: Parsed plan.
        card: Parsed family card or None.
        layers: State layers by id.
        raw_layers: Raw state JSON layers by id.
        idpass: Loaded ID pass or None.

    Returns:
        ``(gated layers, selection rule)``.
    """
    elements = {e["id"]: e for e in (card or {}).get("elements", []) if e.get("id")}
    candidates: list[GatedLayer] = []
    for b in plan.get("bindings", []):
        if b.get("absorbed_by") or b.get("build") is False:
            continue  # detail drawn by another object, or deliberately not built
        if not b.get("pass_index") or b.get("layer") not in layers:
            continue  # pass_index 0 is background: overflow layers carry no ID pass
        ab, src = b.get("answer_bearing"), "plan"
        if ab is None and b.get("element") in elements:
            ab, src = elements[b["element"]].get("answer_bearing"), "card"
        if ab is None:
            src = "unknown"
        col = idpass.column(int(b["pass_index"])) if idpass is not None else None
        candidates.append(
            GatedLayer(b, layers[b["layer"]], raw_layers.get(b["layer"], {}), col, bool(ab), src)
        )
    flagged = [c for c in candidates if c.answer_bearing]
    if flagged:
        return flagged, "answer_bearing"
    unknown = [c for c in candidates if c.source == "unknown"]
    coloured = [c for c in unknown if c.colour_rule in ("keep_exact", "keep_hue")]
    if coloured:
        return coloured, "colour_rule_fallback"
    if unknown:
        return unknown, "all_bound_fallback"
    return [], "no_answer_bearing"


def excluded_bindings(
    plan: dict[str, Any], layers: dict[str, StateLayer], gated: Sequence[GatedLayer]
) -> dict[str, list[str]]:
    """Plan bindings the hard gates do not run on, grouped by why.

    Args:
        plan: Parsed plan.
        layers: State layers by id.
        gated: Output of ``resolve_gated_layers``.

    Returns:
        ``{"absorbed", "not_built", "no_pass_index", "not_in_state", "not_answer_bearing"}``
        lists of layer ids (each binding appears in at most one list).
    """
    gated_ids = {g.id for g in gated}
    out: dict[str, list[str]] = {
        "absorbed": [],
        "not_built": [],
        "no_pass_index": [],
        "not_in_state": [],
        "not_answer_bearing": [],
    }
    for b in plan.get("bindings", []):
        lid = str(b.get("layer"))
        if b.get("absorbed_by"):
            out["absorbed"].append(lid)
        elif b.get("build") is False:
            out["not_built"].append(lid)
        elif not b.get("pass_index"):
            out["no_pass_index"].append(lid)
        elif b.get("layer") not in layers:
            out["not_in_state"].append(lid)
        elif lid not in gated_ids:
            out["not_answer_bearing"].append(lid)
    return out


# --------------------------------------------------------------------------------------------
# video
# --------------------------------------------------------------------------------------------


def probe_video(path: Path) -> dict[str, Any]:
    """Container metadata via ffprobe when available (informational)."""
    info: dict[str, Any] = {"codec": None, "pix_fmt": None, "r_frame_rate": None}
    exe = shutil.which("ffprobe")
    if exe is None or not path.exists():
        return info
    try:
        out = subprocess.run(
            [
                exe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,pix_fmt,r_frame_rate,nb_frames",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        stream = (json.loads(out.stdout or "{}").get("streams") or [{}])[0]
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError):
        return info
    info.update(
        codec=stream.get("codec_name"),
        pix_fmt=stream.get("pix_fmt"),
        r_frame_rate=stream.get("r_frame_rate"),
        nb_frames=stream.get("nb_frames"),
    )
    return info


def iter_video(path: Path) -> Iterator[np.ndarray]:
    """Yield decoded BGR frames."""
    cap = cv2.VideoCapture(str(path))
    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            yield frame
    finally:
        cap.release()


def video_fps(path: Path) -> float:
    """Container frame rate reported by OpenCV."""
    cap = cv2.VideoCapture(str(path))
    try:
        return float(cap.get(cv2.CAP_PROP_FPS))
    finally:
        cap.release()


def evenly_spaced(n_total: int, n: int) -> list[int]:
    """``n`` evenly spaced indices over ``range(n_total)`` including both ends."""
    if n_total <= 0:
        return []
    if n_total <= n:
        return list(range(n_total))
    return sorted({round(i * (n_total - 1) / (n - 1)) for i in range(n)})


def upsample_quarter(mask_q: np.ndarray, height: int, width: int) -> np.ndarray:
    """Nearest upsample of a quarter-resolution mask to full resolution."""
    full = np.repeat(np.repeat(mask_q, QUARTER, axis=0), QUARTER, axis=1)
    return full[:height, :width]


def quarter_to_full(xq: float) -> float:
    """Index coordinate of a quarter-resolution cell centre at full resolution."""
    return float(xq) * QUARTER + (QUARTER - 1) / 2.0


# Full-resolution index coordinates -> quarter-resolution index coordinates.
QUARTER_FROM_FULL = np.array(
    [
        [1.0 / QUARTER, 0.0, -(QUARTER - 1) / (2.0 * QUARTER)],
        [0.0, 1.0 / QUARTER, -(QUARTER - 1) / (2.0 * QUARTER)],
        [0.0, 0.0, 1.0],
    ]
)


def block_downsample(mask: np.ndarray, factor: int = QUARTER) -> np.ndarray:
    """Block-mean coverage of a full-resolution mask (padded to a multiple of ``factor``)."""
    h, w = mask.shape
    hq, wq = math.ceil(h / factor), math.ceil(w / factor)
    pad = np.zeros((hq * factor, wq * factor), dtype=np.float32)
    pad[:h, :w] = mask
    return pad.reshape(hq, factor, wq, factor).mean(axis=(1, 3))


def abstract_source(state: dict[str, Any]) -> Path | None:
    """Readable path to the bench item's own clip (``state.source``), or None.

    In the cluster the recorded path (``/outputs/vbvr-bench/...``) is the file. Offline, set
    ``B500_ABSTRACT_ROOT`` to a directory the recorded path is re-rooted under, so an
    offline re-gate measures the same reference the cluster does.

    Args:
        state: The unit's state document.

    Returns:
        An existing path, or None when the source is absent or unreadable.
    """
    src = state.get("source")
    if not src:
        return None
    direct = Path(str(src))
    if direct.exists():
        return direct
    root = os.environ.get("B500_ABSTRACT_ROOT")
    if root:
        candidate = Path(root) / str(src).lstrip("/")
        if candidate.exists():
            return candidate
    return None


def warp_state_quarter(
    mask: np.ndarray, hom: np.ndarray, width: int, height: int, wq: int, hq: int
) -> np.ndarray:
    """Project a state mask the way the engine renders it: warp full-size, then block-downsample.

    Warping the already-downsampled mask with a quarter-conjugated homography quantises the
    shape before it is placed, which loses a whole quarter cell wherever an edge falls
    mid-cell. The engine rasterises at full resolution and the ID pass is downsampled from
    that, so the gate must do the same or it measures its own resampling. Measured on
    G-160/00004 (a black numeral decal the engine paints from the state mask): the old order
    read IoU 0.657-0.941 against the ID pass, byte-identical across four different worlds --
    the signature of an instrument artifact; this order reads 1.0000 in every one.

    Args:
        mask: Full-resolution boolean state mask.
        hom: State-to-frame homography (full resolution).
        width: Frame width.
        height: Frame height.
        wq: ID-pass quarter width.
        hq: ID-pass quarter height.

    Returns:
        Boolean quarter-resolution mask aligned with the ID pass.
    """
    full = cv2.warpPerspective(
        mask.astype(np.uint8), hom, (width, height), flags=cv2.INTER_NEAREST
    ).astype(bool)
    return (block_downsample(full) >= 0.5)[:hq, :wq]


def _kernel(radius: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))


# --------------------------------------------------------------------------------------------
# gates
# --------------------------------------------------------------------------------------------


def entry(status: str, value: Any, threshold: Any, op: str, **detail: Any) -> dict[str, Any]:
    """One gate (or per-layer) record."""
    rec: dict[str, Any] = {"status": status, "value": value, "threshold": threshold, "op": op}
    rec.update(detail)
    return rec


def _round(x: Any, nd: int = 4) -> Any:
    if x is None:
        return None
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), nd)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def aggregate(
    per_layer: list[dict[str, Any]], op: str, empty_status: str = "FAIL", note: str = ""
) -> dict[str, Any]:
    """Collapse per-layer records into one gate: worst value, FAIL if any layer fails."""
    if not per_layer:
        return entry(empty_status, None, None, op, per_layer=[], note=note or "no gated layers")
    measured = [r for r in per_layer if r["status"] != "SKIP" and r["value"] is not None]
    failed = [r for r in per_layer if r["status"] == "FAIL"]

    def badness(r: dict[str, Any]) -> float:
        # Layers can differ in unit (hue degrees vs ΔE00) and threshold (0.50 vs 0.75 IoU),
        # so the worst layer is the one closest to (or furthest past) its own threshold.
        v, t = float(r["value"]), float(r["threshold"] or 0.0)
        if op == "<=":
            return v / t if t > 0 else v
        return t / v if v > 0 else float("inf")

    if failed and any(r["value"] is None for r in failed):
        worst = next(r for r in failed if r["value"] is None)
    elif measured:
        worst = max(measured, key=badness)
    else:
        worst = failed[0] if failed else per_layer[0]
    status = "FAIL" if failed else ("PASS" if measured else "SKIP")
    return entry(
        status,
        worst.get("value"),
        worst.get("threshold"),
        op,
        worst_layer=worst.get("layer"),
        failed_layers=[r["layer"] for r in failed],
        per_layer=per_layer,
        **({"note": note} if note else {}),
    )


@dataclass
class UnitInputs:
    """Everything one render's gates read."""

    render_dir: Path
    plan_path: Path
    plan: dict[str, Any]
    state_path: Path
    state: dict[str, Any]
    card: dict[str, Any] | None
    render: dict[str, Any] | None
    idpass: IdPass | None
    masks: StateMasks
    # real-v2 inputs (SPEC §4), loaded only for a v2 plan; None on the v1 path.
    v2: bool = False
    geometry: Any = None  # gate_real.Geometry
    matpass: IdPass | None = None
    descriptors: Any = None  # gate_real.Descriptors
    assets_root: Path | None = None


def load_unit(
    render_dir: Path,
    plan_path: Path,
    state_path: Path | None = None,
    card_path: Path | None = None,
    root: Path | None = None,
    objects_dir: Path | None = None,
    assets_root: Path | None = None,
) -> UnitInputs:
    """Load a render unit's inputs.

    Args:
        render_dir: Render directory.
        plan_path: Plan JSON.
        state_path: State JSON; default is the plan's ``state`` field, then
            ``<root>/state/<F>/<S>/state.json``.
        card_path: Family card; default ``configs/bench500/families/<F>.json`` when present.
        root: Output root used for the state fallback.
        objects_dir: Object descriptor directory for a v2 plan (default
            ``configs/bench500/objects``).
        assets_root: Root the descriptors' ``build.blend`` paths resolve under (provenance).

    Returns:
        Loaded inputs.

    Raises:
        GateInputError: When the plan or state cannot be read.
    """
    if not plan_path.exists():
        raise GateInputError(f"plan missing: {plan_path}")
    plan = json.loads(plan_path.read_text())
    fam, sample = plan.get("family"), plan.get("sample")
    tried = []
    if state_path is None:
        for cand in (
            Path(plan["state"]) if plan.get("state") else None,
            root / "state" / str(fam) / str(sample) / "state.json" if root is not None else None,
            plan_path.parents[3] / "state" / str(fam) / str(sample) / "state.json"
            if len(plan_path.parents) > 3
            else None,
        ):
            if cand is None:
                continue
            tried.append(str(cand))
            if cand.exists():
                state_path = cand
                break
    if state_path is None or not state_path.exists():
        raise GateInputError(f"state missing (tried {tried or [str(state_path)]})")
    state = json.loads(state_path.read_text())
    if card_path is None and fam and (DEFAULT_CARDS / f"{fam}.json").exists():
        card_path = DEFAULT_CARDS / f"{fam}.json"
    card = (
        json.loads(card_path.read_text()) if card_path is not None and card_path.exists() else None
    )
    render_json = render_dir / "render.json"
    render = json.loads(render_json.read_text()) if render_json.exists() else None
    idpass_path = render_dir / "idpass.npz"
    idpass = load_idpass(idpass_path) if idpass_path.exists() else None
    masks = StateMasks(
        state_path.parent / "masks.npz",
        int(state["width"]),
        int(state["height"]),
        int(state["frames"]),
    )
    unit = UnitInputs(render_dir, plan_path, plan, state_path, state, card, render, idpass, masks)
    import gate_real as real  # lazy: the v1 path never imports it

    if real.plan_is_v2(plan):
        unit.v2 = True
        geometry_path = render_dir / "geometry.npz"
        unit.geometry = real.load_geometry(geometry_path) if geometry_path.exists() else None
        matpass_path = render_dir / "matpass.npz"
        unit.matpass = load_idpass(matpass_path) if matpass_path.exists() else None
        unit.descriptors = real.load_descriptors(
            objects_dir if objects_dir is not None else real.DEFAULT_OBJECTS_DIR
        )
        unit.assets_root = assets_root if assets_root is not None else real.DEFAULT_ASSETS_ROOT
    return unit


def _native(state: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    out = plan.get("output") or {}
    return {
        "width": int(state.get("width", out.get("width", 0))),
        "height": int(state.get("height", out.get("height", 0))),
        "fps": float(state.get("fps", out.get("fps", 0.0))),
        "frames": int(state.get("frames", out.get("frames", 0))),
    }


def _find_number(d: Any, keys: Sequence[str]) -> float | None:
    if not isinstance(d, dict):
        return None
    for k in keys:
        v = d.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def plan_refusal(plan: Any) -> dict[str, Any] | None:
    """Why the generic engine refuses a plan (``engine_geometry.plan_refusal``), else None.

    Args:
        plan: Parsed plan JSON.

    Returns:
        ``{"plan_schema", "plan_status", "reason"}`` when the plan is not renderable, else None.
    """
    refuse = getattr(eg, "plan_refusal", None)
    if refuse is not None:
        return refuse(plan)
    if not isinstance(plan, dict):
        return {"plan_schema": None, "plan_status": None, "reason": "plan is not a JSON object"}
    status = plan.get("status")
    if plan.get("schema") == PLAN_SCHEMA and status in RENDERABLE_PLAN_STATUSES:
        return None
    return {
        "plan_schema": plan.get("schema"),
        "plan_status": status,
        "reason": f"plan schema {plan.get('schema')!r} status {status!r} is not renderable",
    }


def not_rendered_reason(
    plan_path: Path, render_dir: Path, card_path: Path | None = None
) -> dict[str, Any] | None:
    """Why a unit has no gateable render, or None when it should be gated normally.

    A unit is ``not_rendered`` when (a) its plan is missing and ``plans/<F>/<S>/blocked.json``
    exists (the compiler blocked the sample), (b) the generic engine refuses the plan
    (``plan_refusal``: ``needs_plugin``, a missing or unknown status, another schema) and no
    plugin engine recorded a complete render (``render.json.plugin``), or (c)
    ``render.json.status`` says the engine refused or skipped the plan (a stale refusal is
    never overridden by leftover ``video.mp4``/``idpass.npz`` from an earlier render).

    Args:
        plan_path: Plan JSON path (may not exist).
        render_dir: Render directory (may not exist).
        card_path: Family card, read for a ``plugin.reason``.

    Returns:
        ``{"source", "reason", "plan_status", "render_status", ...}`` or None.
    """
    render_json = render_dir / "render.json"
    try:
        render = json.loads(render_json.read_text()) if render_json.exists() else None
    except (OSError, ValueError):
        render = None
    render_status = (render or {}).get("status")
    if not plan_path.exists():
        blocked_path = plan_path.parent / "blocked.json"
        if not blocked_path.exists():
            return None
        try:
            blocked = json.loads(blocked_path.read_text())
        except (OSError, ValueError):
            blocked = {}
        reasons = blocked.get("reasons") or []
        return {
            "source": "blocked",
            "reason": "sample blocked by the plan compiler: "
            + ("; ".join(str(r) for r in reasons) or "no reason recorded"),
            "plan_status": blocked.get("status", "blocked"),
            "render_status": render_status,
            "family": blocked.get("family", plan_path.parent.parent.name),
            "sample": blocked.get("sample", plan_path.parent.name),
            "blocked_file": str(blocked_path),
        }
    try:
        plan = json.loads(plan_path.read_text())
    except (OSError, ValueError):
        return None  # an unreadable plan is an input error, not a verdict
    refusal = plan_refusal(plan)
    status = plan.get("status") if isinstance(plan, dict) else None
    if refusal is not None:
        if render is not None and render.get("plugin") and render_status == "complete":
            return None
        # A DIAGNOSTIC render (blender_engine --allow-plan-status) of a plan the compiler
        # refused: the engine stamped which status it overrode, so gate it and let the marks
        # say what the refusal costs.  The plan's own refusals stay in the plan; nothing here
        # promises the answer survived.
        if (
            render is not None
            and render_status == "complete"
            and render.get("diagnostic_plan_status")
            and render.get("diagnostic_plan_status") == status
        ):
            return None
        reason = str(refusal.get("reason") or f"plan status {status!r}")
        if status == "needs_plugin":
            fam = plan.get("family")
            if card_path is None and fam and (DEFAULT_CARDS / f"{fam}.json").exists():
                card_path = DEFAULT_CARDS / f"{fam}.json"
            if card_path is not None and card_path.exists():
                try:
                    plugin = json.loads(card_path.read_text()).get("plugin") or {}
                except (OSError, ValueError):
                    plugin = {}
                if plugin.get("reason"):
                    reason += f" -- card: {plugin['reason']}"
        out = {
            "source": "plan",
            "reason": reason,
            "plan_status": status,
            "render_status": render_status,
        }
        if render_status == "complete":
            out["note"] = "a complete render exists but no plugin engine produced it; not gated"
        return out
    if render_status in NOT_RENDERED_RENDER_STATUSES:
        refused = (render or {}).get("refusal") or {}
        detail = (
            refused.get("reason") or (render or {}).get("reason") or (render or {}).get("error")
        )
        return {
            "source": "render",
            "reason": f"engine status {render_status}" + (f": {detail}" if detail else ""),
            "plan_status": status,
            "render_status": render_status,
        }
    return None


def not_rendered_record(plan_path: Path, render_dir: Path, info: dict[str, Any]) -> dict[str, Any]:
    """A ``bench500-gate/v1`` record with verdict ``not_rendered`` (no gate was run).

    Every hard gate is ``SKIP`` with the reason as its note and every soft metric is None, so
    consumers that index ``hard``/``soft`` keep working; ``failed`` is empty because nothing
    failed — the candidate simply does not exist. Selection treats it as ineligible.

    Args:
        plan_path: Plan JSON path (may not exist for a blocked sample).
        render_dir: Render directory.
        info: Output of ``not_rendered_reason``.

    Returns:
        The gate record.
    """
    plan: dict[str, Any] = {}
    plan_sha = None
    if plan_path.exists():
        raw = plan_path.read_bytes()
        plan_sha = hashlib.sha256(raw).hexdigest()
        plan = json.loads(raw)
    domain = plan.get("domain_index")
    if domain is None and plan_path.stem.isdigit():
        domain = int(plan_path.stem)
    reason = str(info.get("reason", ""))
    import gate_real as real  # lazy: the v1 path never imports it

    v2 = real.plan_is_v2(plan)
    record = {
        "schema": SCHEMA_V2 if v2 else V1_SCHEMA,
        "gate_version": GATE_VERSION_V2 if v2 else V1_GATE_VERSION,
        "family": plan.get("family", info.get("family")),
        "sample": plan.get("sample", info.get("sample")),
        "domain_index": domain,
        "domain_key": plan.get("domain_key"),
        "render_dir": str(render_dir),
        "video": str(render_dir / "video.mp4"),
        "plan": str(plan_path),
        "plan_sha256": plan_sha,
        "state": plan.get("state"),
        "verdict": NOT_RENDERED,
        "failed": [],
        "not_rendered": info,
        "gated_layers": [],
        "gated_rule": None,
        "hard": {
            g: entry("SKIP", None, None, "", note=f"not rendered: {reason}")
            for g in (HARD_GATES_V2 if v2 else HARD_GATES)
        },
        "soft": {k: None for k in SOFT_KEYS},
        "notes": [reason] + ([info["note"]] if info.get("note") else []),
        "gate_seconds": 0.0,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    record["summary"] = f"NOT_RENDERED  {reason}"
    return record


OCCLUDED_SPLIT_FRAC = 0.5  # share of the gap between pieces another pass must hold


def _occluded_split(idp: IdPass, mask: np.ndarray, f: int, col: int) -> bool:
    """True when the gap inside a layer's ID mask is held by another pass (occlusion, not split)."""
    pts = np.argwhere(mask)
    if len(pts) < 3:
        return False
    hull = cv2.convexHull(pts[:, ::-1].astype(np.int32))
    filled = np.zeros(mask.shape, dtype=np.uint8)
    cv2.fillPoly(filled, [hull], 1)
    gap = filled.astype(bool) & ~mask
    if not gap.any():
        return False
    other = np.zeros(mask.shape, dtype=bool)
    for c in range(len(idp.pass_index)):
        if c == col or f >= idp.frames or idp.count[f, c] == 0:
            continue
        other |= idp.mask(f, c)
    return float(other[gap].mean()) >= OCCLUDED_SPLIT_FRAC


def identity_layers(
    u: UnitInputs, gated: Sequence[GatedLayer], kept: dict[int, np.ndarray]
) -> list[dict[str, Any]]:
    """v3 ``identity`` (GATE-ADAPTATION §2.6): a gated pass must be ONE object.

    Nothing in v1/v2 checks that the ID region of a gated pass is connected. A detached lid, a
    floating label or a part that lost its ``pass_index`` reads as a partly-present object and
    is caught only by luck, and only at build time. With layered construction, booleans and
    emitted parts this is the most likely new defect class.

    Per gated layer, on every sampled frame the layer's quarter-resolution ID mask must have
    exactly one 8-connected component holding at least ``IDENTITY_MAIN_FRAC`` of its cells, on
    at least ``IDENTITY_MIN_FRAC`` of the frames read. A layer whose ABSTRACT state is itself
    multi-component (a scatter of dots bound as one layer, O-27) declares
    ``components_expected: n`` in its binding and is compared to that instead.

    Args:
        u: Unit inputs.
        gated: Gated layers.
        kept: Sampled valid frames (only their frame numbers are used).

    Returns:
        Per-layer records.
    """
    out: list[dict[str, Any]] = []
    if u.idpass is None:
        return out
    idp = u.idpass
    for g in gated:
        base = {"layer": g.id, "pass_index": g.binding.get("pass_index"), "archetype": g.archetype}
        expected_n = int(g.binding.get("components_expected") or 1)
        if g.col is None:
            out.append(
                entry(
                    "SKIP",
                    None,
                    IDENTITY_MIN_FRAC,
                    ">=",
                    **base,
                    note="pass_index absent from idpass",
                )
            )
            continue
        flags: list[bool] = []
        counts: list[int] = []
        shares: list[float] = []
        frames_here = [f for f in sorted(kept) if f < idp.frames and idp.count[f, g.col] > 0]
        areas = [int(idp.mask(f, g.col).sum()) for f in frames_here]
        typical = float(np.median(areas)) if areas else 0.0
        for f, total in zip(frames_here, areas):
            if total < SIL_MIN_CELLS:
                continue  # below the quarter pass's resolution: speckle, not identity
            if typical and total < PARTIAL_AREA_FRAC * typical:
                # Another object hides most of the layer this frame: what is left may well be
                # two slivers, and that is occlusion, not a detached part.
                continue
            mask = idp.mask(f, g.col)
            if _occluded_split(idp, mask, f, g.col):
                # The gap between the pieces is filled by another built pass -- an occluder
                # standing in front of one body, not a body that came apart. A detached part
                # has GROUND between its pieces, so this excuse cannot cover it.
                continue
            n, labels = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
            sizes = np.bincount(labels.ravel())[1:]
            if not len(sizes):
                continue
            share = float(sizes.max()) / float(total)
            counts.append(int(n - 1))
            shares.append(share)
            flags.append(int(n - 1) <= expected_n and share >= IDENTITY_MAIN_FRAC)
        if not flags:
            out.append(
                entry(
                    "SKIP",
                    None,
                    IDENTITY_MIN_FRAC,
                    ">=",
                    **base,
                    note="no sampled frame resolves the pass above the speckle floor",
                )
            )
            continue
        frac = float(np.mean(flags))
        out.append(
            entry(
                "PASS" if frac >= IDENTITY_MIN_FRAC else "FAIL",
                _round(frac),
                IDENTITY_MIN_FRAC,
                ">=",
                **base,
                components_expected=expected_n,
                max_components=int(max(counts)),
                median_components=int(np.median(counts)),
                min_main_share=_round(float(min(shares))),
                main_share_required=IDENTITY_MAIN_FRAC,
                frames=len(flags),
                frames_split=int(len(flags) - sum(flags)),
            )
        )
    return out


def gate_unit(
    u: UnitInputs,
    sample_frames: int = SAMPLE_FRAMES,
    v3: bool = False,
    report_only: bool = True,
) -> dict[str, Any]:
    """Run every hard gate and soft metric on one render.

    Args:
        u: Loaded unit inputs.
        sample_frames: Frames sampled for the per-pixel content gates.
        v3: Split the record into an ANSWER gate (``hard``, the only thing that vetoes) and an
            APPEARANCE report (``appearance``, measured and ranked on, never a veto) --
            GATE-ADAPTATION §1. Requires a v2 plan: embodiment, identity and the footprint
            channel all read ``geometry.npz``, which only a v2 plan's engine writes. On a v1
            plan the flag is ignored and a note says so.
        report_only: v3 only. Record ``report_only: true`` and carry ``verdict_strict`` -- what
            the verdict WOULD be if the appearance marks still vetoed -- so the first full pass
            throws nothing away before a human has looked at it. On by default.

    Returns:
        The gate record (verdict ``not_rendered`` when the plan is not renderable or the engine
        refused it; see ``not_rendered_reason``).
    """
    info = not_rendered_reason(u.plan_path, u.render_dir)
    if info is not None:
        return not_rendered_record(u.plan_path, u.render_dir, info)
    t0 = time.time()
    native = _native(u.state, u.plan)
    width, height, n_frames = native["width"], native["height"], native["frames"]
    diag = math.hypot(width, height)
    video = u.render_dir / "video.mp4"
    hard: dict[str, dict[str, Any]] = {}
    notes: list[str] = []

    raw_layers = {x["id"]: x for x in u.state.get("static_layers", [])}
    raw_layers.update({x["id"]: x for x in u.state.get("tracks", [])})
    layers = build_state_layers(u.state, u.masks)
    gated, gated_rule = resolve_gated_layers(u.plan, u.card, layers, raw_layers, u.idpass)
    excluded = excluded_bindings(u.plan, layers, gated)
    # real-v2 (SPEC §4): every branch below that reads ``v2``, ``model`` or ``g.body_test`` is
    # inert on a v1 plan, whose record stays byte-identical to the frozen v1 instrument's.
    v2 = bool(u.v2)
    if v3 and not v2:
        notes.append(
            "--v3 ignored: the v3 answer gate reads geometry.npz (embodiment, identity, the "
            "footprint channel), which only a bench500-plan/v2 plan's engine writes"
        )
        v3 = False
    real: Any = None
    glue: Any = None
    if v2:
        import gate_real as real
        import gate_real_unit as glue
    ungateable = [
        str(b.get("layer"))
        for b in u.plan.get("bindings", [])
        if b.get("answer_bearing")
        and not b.get("absorbed_by")
        and b.get("build") is not False
        and not b.get("pass_index")
    ]
    if ungateable:
        notes.append(f"answer-bearing layers without an ID pass are not gated: {ungateable}")
    view = str(u.plan.get("view", (u.plan.get("camera") or {}).get("mode", "top_down")))
    view = "side" if view == "side" else "top_down"

    projection: np.ndarray | None = None
    cam_pos: np.ndarray | None = None
    camera_error = None
    if u.render is None:
        camera_error = "render.json missing"
    else:
        try:
            projection, cam_pos = projection_matrix(u.render, width, height)
        except (GateInputError, KeyError, ValueError, np.linalg.LinAlgError) as exc:
            camera_error = f"camera unusable: {exc}"
    mapping = (u.render or {}).get("world_mapping") or {}
    world_side = float(mapping.get("world_side", WORLD_SIDE))
    render_meta = u.render or {}
    ray_compensated = ray_compensation(render_meta)
    # The engine may fall back to another archetype; the silhouette bar follows what was built.
    built = {
        str(b.get("layer")): b.get("archetype")
        for b in render_meta.get("bindings") or []
        if isinstance(b, dict) and b.get("archetype")
    }
    for g in gated:
        if built.get(g.id):
            g.built_archetype = str(built[g.id])
    tilt_deg = float((u.plan.get("camera") or {}).get("tilt_deg", 0.0) or 0.0)
    if v2:
        glue.prepare_layers(
            u, gated, raw_layers, width, height, world_side, tilt_deg, render_meta, v3
        )

    def homography(g: GatedLayer) -> np.ndarray | None:
        if projection is None:
            return None
        if g.build == "model":
            # D3: a model sits on its base and its footprint channel lies ON the plane, so it
            # projects at offset 0 with no ray compensation (gate design §3.1).
            return plane_homography(projection, view, width, height, 0.0, world_side)
        # A ray-compensated engine slides tall geometry along the camera ray through its
        # footprint, so the body projects exactly where its n = 0 plane point does; otherwise
        # the visible body is centred about half its height above the plane.
        if ray_compensated:
            return plane_homography(projection, view, width, height, 0.0, world_side)
        h = float(g.binding.get("height_world", 0.0) or 0.0) / 2.0
        if view == "side":
            sign = 1.0 if cam_pos is None or cam_pos[1] <= 0 else -1.0
        else:
            sign = 1.0 if cam_pos is None or cam_pos[2] >= 0 else -1.0
        return plane_homography(projection, view, width, height, sign * h, world_side)

    homs = {g.id: homography(g) for g in gated}

    # ---------------------------------------------------------------- frame sampling
    sampled = set(evenly_spaced(n_frames, sample_frames))
    for g in gated:
        present = np.nonzero(g.layer.present)[0]
        in_sample = [f for f in present if f in sampled]
        if len(in_sample) < LAYER_MIN_SAMPLES and len(present):
            picks = evenly_spaced(len(present), LAYER_MIN_SAMPLES)
            sampled.update(int(present[i]) for i in picks)

    # ---------------------------------------------------------------- stream the video
    fmt_info = probe_video(video)
    decoded = 0
    shape_seen: tuple[int, int] | None = None
    frame_luma: list[float] = []
    black: list[int] = []
    white: list[int] = []
    kept: dict[int, np.ndarray] = {}
    pair_values: list[float] = []
    pair_bg_frac: list[float] = []
    # Fallback when the 16 px blocks leave no static background (small or crowded frames):
    # quarter-resolution 4 px cells outside the moving objects grown by one cell.
    fine_values: list[float] = []
    fine_bg_frac: list[float] = []
    prev_fine: np.ndarray | None = None
    prev_blocks: np.ndarray | None = None
    prev_valid = False
    dil_cells = max(1, math.ceil(max(STAB_DILATE_PX, STAB_DILATE_DIAG_FRAC * diag) / QUARTER))
    dil_kernel = _kernel(dil_cells)
    # v2: a moving pass's cast shadow sweeps "static" blocks too, so the shadow polygons of
    # every pass that moved join the exclusion (SPEC §4.1 stability; geometry.npz only).
    shadow_union = None
    if v2 and u.geometry is not None and u.idpass is not None:
        shadow_union = glue.shadow_union_fn(u.geometry, u.idpass, width, height)
    if video.exists():
        for f, frame in enumerate(iter_video(video)):
            decoded += 1
            shape_seen = frame.shape[:2]
            luma = display_luma(frame)
            sub = luma[::4, ::4]
            p1, p99 = np.percentile(sub, [1, 99])
            frame_luma.append(float(luma.mean()))
            is_black, is_white = p99 < BLACK_P99, p1 > WHITE_P1
            if is_black:
                black.append(f)
            if is_white:
                white.append(f)
            valid = not (is_black or is_white)
            if f in sampled and valid:
                kept[f] = frame
            hb, wb = luma.shape[0] // STAB_BLOCK, luma.shape[1] // STAB_BLOCK
            blocks = (
                luma[: hb * STAB_BLOCK, : wb * STAB_BLOCK]
                .reshape(hb, STAB_BLOCK, wb, STAB_BLOCK)
                .mean(axis=(1, 3))
            )
            hf, wf = luma.shape[0] // QUARTER, luma.shape[1] // QUARTER
            fine = (
                luma[: hf * QUARTER, : wf * QUARTER]
                .reshape(hf, QUARTER, wf, QUARTER)
                .mean(axis=(1, 3))
            )
            if (
                prev_blocks is not None
                and valid
                and prev_valid
                and blocks.shape == prev_blocks.shape
            ):
                bg_blocks = np.ones_like(blocks, dtype=bool)
                if u.idpass is not None and f < u.idpass.frames:
                    cols = u.idpass.changed_columns(f)
                    if cols:
                        moving = u.idpass.union(f, cols) | u.idpass.union(f - 1, cols)
                        if shadow_union is not None:
                            moving |= shadow_union(f, cols) | shadow_union(f - 1, cols)
                        moving = cv2.dilate(moving.astype(np.uint8), dil_kernel).astype(bool)
                        per = STAB_BLOCK // QUARTER
                        need_h, need_w = hb * per, wb * per
                        grid = np.zeros((need_h, need_w), dtype=bool)
                        mh, mw = min(need_h, moving.shape[0]), min(need_w, moving.shape[1])
                        grid[:mh, :mw] = moving[:mh, :mw]
                        bg_blocks = ~grid.reshape(hb, per, wb, per).any(axis=(1, 3))
                if bg_blocks.any():
                    diff = np.abs(blocks - prev_blocks)[bg_blocks]
                    pair_values.append(float(np.percentile(diff, 95)))
                    pair_bg_frac.append(float(bg_blocks.mean()))
                elif not pair_values and prev_fine is not None:
                    static = np.ones(fine.shape, dtype=bool)
                    if u.idpass is not None and f < u.idpass.frames:
                        cols = u.idpass.changed_columns(f)
                        if cols:
                            moving = u.idpass.union(f, cols) | u.idpass.union(f - 1, cols)
                            if shadow_union is not None:
                                moving |= shadow_union(f, cols) | shadow_union(f - 1, cols)
                            moving = cv2.dilate(moving.astype(np.uint8), _kernel(1)).astype(bool)
                            mh = min(static.shape[0], moving.shape[0])
                            mw = min(static.shape[1], moving.shape[1])
                            static[:mh, :mw] = ~moving[:mh, :mw]
                    if static.mean() >= STAB_FINE_MIN_FRAC:
                        diff = np.abs(fine - prev_fine)[static]
                        fine_values.append(float(np.percentile(diff, 95)))
                        fine_bg_frac.append(float(static.mean()))
            prev_blocks, prev_valid, prev_fine = blocks, valid, fine
    reported_frames = None
    if video.exists():
        cap = cv2.VideoCapture(str(video))
        reported_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()

    # ---------------------------------------------------------------- format
    fps = video_fps(video) if video.exists() else 0.0
    status_field = (u.render or {}).get("status")
    fps_ok = abs(fps - native["fps"]) <= FPS_ABS_TOL + FPS_REL_TOL * native["fps"]
    fmt_value = {
        "width": shape_seen[1] if shape_seen else None,
        "height": shape_seen[0] if shape_seen else None,
        "fps": _round(fps, 4),
        "frames": decoded,
    }
    fmt_fail = []
    if not video.exists():
        fmt_fail.append("video.mp4 missing")
    elif decoded == 0:
        fmt_fail.append("video does not decode")
    else:
        if shape_seen != (height, width):
            fmt_fail.append("resolution")
        if not fps_ok:
            fmt_fail.append("fps")
        if decoded != n_frames:
            fmt_fail.append("frame count")
    if status_field is not None and str(status_field) != "complete":
        fmt_fail.append(f"render status {status_field}")
    plan_sha = hashlib.sha256(u.plan_path.read_bytes()).hexdigest()
    render_plan_sha = (u.render or {}).get("plan_sha256", (u.render or {}).get("plan_hash"))
    hard["format"] = entry(
        "FAIL" if fmt_fail else "PASS",
        fmt_value,
        native,
        "==",
        failures=fmt_fail,
        container=fmt_info,
        reported_frame_count=reported_frames,
        render_status=status_field,
        plan_hash_match=None if render_plan_sha is None else render_plan_sha == plan_sha,
    )

    # ---------------------------------------------------------------- technical
    if decoded == 0:
        hard["technical"] = entry(
            "FAIL", None, [LUMA_MIN, LUMA_MAX], "in", note="no frames decoded"
        )
    else:
        lum = np.array(frame_luma)
        out_of_range = [int(i) for i in np.nonzero((lum < LUMA_MIN) | (lum > LUMA_MAX))[0]]
        bad = sorted(set(out_of_range) | set(black) | set(white))
        truncated = reported_frames is not None and reported_frames > decoded
        hard["technical"] = entry(
            "FAIL" if bad or truncated else "PASS",
            {
                "min_frame_mean_luma": _round(lum.min()),
                "max_frame_mean_luma": _round(lum.max()),
                "black_frames": len(black),
                "white_frames": len(white),
                "out_of_range_frames": len(out_of_range),
            },
            {
                "frame_mean_luma": [LUMA_MIN, LUMA_MAX],
                "black_p99_below": BLACK_P99,
                "white_p1_above": WHITE_P1,
            },
            "in",
            bad_frames=bad[:20],
            clip_mean_luma=_round(lum.mean()),
            decode_truncated=bool(truncated),
        )

    # ---------------------------------------------------------------- placement + presence
    place_thr = max(PLACEMENT_MIN_PX, PLACEMENT_DIAG_FRAC * diag)
    subresolution_note = (
        f"below measurable size ({MIN_MEASURABLE_AREA_PX} px projected state area); "
        "placement and presence still gate it"
    )
    placement_layers: list[dict[str, Any]] = []
    presence_layers: list[dict[str, Any]] = []
    missing_input = None
    if u.idpass is None:
        missing_input = "idpass.npz missing"
    pass_rgb = {
        int(b["pass_index"]): np.array(layers[b["layer"]].rgb, dtype=np.float64)
        for b in u.plan.get("bindings", [])
        if b.get("pass_index") and b.get("layer") in layers
    }
    background_rgb = np.array(
        (u.state.get("background") or {}).get("rgb") or [255, 255, 255], dtype=np.float64
    )
    static_masks: dict[str, np.ndarray | None] = {}

    def layer_mask(layer: StateLayer, f: int) -> np.ndarray | None:
        if layer.kind == "static":
            if layer.id not in static_masks:
                static_masks[layer.id] = state_mask(layer, 0, u.masks, raw_layers[layer.id])
            return static_masks[layer.id]
        return state_mask(layer, f, u.masks, raw_layers[layer.id])

    def layer_bbox(layer: StateLayer, f: int) -> Sequence[float] | None:
        box = (raw_layers[layer.id] if layer.kind == "static" else layer.entries.get(f, {})).get(
            "bbox"
        )
        return box if box is not None and len(box) == 4 else None

    def projected_area(g: GatedLayer, f: int) -> float:
        hm = homs[g.id]
        area = float(g.layer.area[f])
        if hm is None or not np.isfinite(g.layer.cx[f]):
            return area
        return area * area_scale(hm, float(g.layer.cx[f]), float(g.layer.cy[f]))

    def projected_thickness(g: GatedLayer, f: int) -> float:
        # Short side of the layer's state box at f (inclusive rows/columns), on screen.
        box = layer_bbox(g.layer, f)
        hm = homs[g.id]
        if box is None or hm is None or not np.isfinite(g.layer.cx[f]):
            return float("inf")
        short = min(box[2] - box[0], box[3] - box[1]) + 1.0
        return short * math.sqrt(
            max(area_scale(hm, float(g.layer.cx[f]), float(g.layer.cy[f])), 0.0)
        )

    def occluded(g: GatedLayer, f: int) -> bool:
        # In the abstract clip a layer can be fully covered by another (the agent passing over
        # a digit); the object-index pass then legitimately reports it absent.
        own = layer_mask(g.layer, f)
        if own is None or not own.any():
            return False
        ys, xs = np.nonzero(own)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        own_crop = own[y0:y1, x0:x1]
        covered = np.zeros_like(own_crop)
        for other in layers.values():
            if other.id == g.id or not other.present[f]:
                continue
            box = layer_bbox(other, f)
            if box is not None and (box[0] > x1 or box[2] < x0 or box[1] > y1 or box[3] < y0):
                continue
            m = layer_mask(other, f)
            if m is not None:
                covered |= m[y0:y1, x0:x1]
        return float(covered[own_crop].mean()) >= OCCLUDED_FRAC

    def visible_centroid(layer: StateLayer, f: int) -> tuple[float, float, int] | None:
        # (x, y, visible pixel count) of the part of the layer no other layer covers.
        own = layer_mask(layer, f)
        if own is None or not own.any():
            return None
        ys, xs = np.nonzero(own)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        visible = own[y0:y1, x0:x1].copy()
        for other in layers.values():
            if other.id == layer.id or not other.present[f]:
                continue
            box = layer_bbox(other, f)
            if box is not None and (box[0] > x1 or box[2] < x0 or box[1] > y1 or box[3] < y0):
                continue
            m = layer_mask(other, f)
            if m is not None:
                visible &= ~m[y0:y1, x0:x1]
        centre = uncovered_centroid(visible, [], (x0, y0))
        return None if centre is None else (centre[0], centre[1], int(visible.sum()))

    def chan(g: GatedLayer) -> tuple[IdPass | None, int | None]:
        # The pass a layer's position is read on: the footprint channel wherever the engine
        # wrote a ``geometry.npz`` row for the binding (an IdPass rasterised from it, gate
        # design §3.1), the object pass otherwise. v3 (GATE-ADAPTATION §0.4, §5.2) drops the
        # ``build == "model"`` key: an asymmetric detailed ``proc:`` body's rendered centroid is
        # not its abstract centroid either -- a handle or a 30-degree tilt pulls the silhouette
        # centroid several percent of the diagonal, and neither is a displacement.
        if g.footprint_pass is not None:
            return g.footprint_pass, 0
        if g.build == "model":
            return None, None
        return u.idpass, g.col

    def box_distance(g: GatedLayer, f: int) -> float | None:
        # How far the ID pass's centroid lies OUTSIDE the layer's projected state box, grown by
        # SPECK_BOX_MARGIN_PX (0.0 when it is inside). Used wherever a centroid comparison is
        # ill-conditioned -- a speck, a stroke, a layer the render mostly hides.
        box = layer_bbox(g.layer, f)
        hm = homs[g.id]
        idp, col = chan(g)
        if box is None or hm is None or idp is None or col is None:
            return None
        bx, by = apply_homography(
            hm,
            np.array([box[0], box[2], box[2], box[0]], dtype=np.float64),
            np.array([box[1], box[1], box[3], box[3]], dtype=np.float64),
        )
        ix, iy = (float(v) for v in idp.centroid[f, col])
        dx = max(float(bx.min()) - SPECK_BOX_MARGIN_PX - ix, 0.0)
        dx = max(dx, ix - float(bx.max()) - SPECK_BOX_MARGIN_PX)
        dy = max(float(by.min()) - SPECK_BOX_MARGIN_PX - iy, 0.0)
        dy = max(dy, iy - float(by.max()) - SPECK_BOX_MARGIN_PX)
        return math.hypot(dx, dy)

    def render_cover(g: GatedLayer, f: int) -> bool:
        # Another BUILT object stands between the camera and this layer: the ID pass puts some
        # other pass on (near enough) all of the layer's projected footprint. Unlike
        # ``same_colour_cover`` this does not care what the occluder's abstract colour is --
        # a solid prop hides what is under it whatever colour the abstract painted it.
        # G-136's dots are covered by the red answer RING that circles them (the abstract ring
        # is a 2.8 px outline that the engine lays down at its presented width), on exactly the
        # frames the production gate called absent, identically in all five worlds.
        hm = homs[g.id]
        sm = layer_mask(g.layer, f)
        if hm is None or sm is None or u.idpass is None or g.col is None:
            return False
        if f >= u.idpass.frames:
            return False
        warped = warp_state_quarter(sm, hm, width, height, u.idpass.wq, u.idpass.hq)
        if not warped.any():
            return False
        cover = np.zeros_like(warped)
        for c in range(len(u.idpass.pass_index)):
            if c == g.col or u.idpass.count[f, c] == 0:
                continue
            cover |= u.idpass.mask(f, c)
        return float(cover[warped].mean()) >= OCCLUDED_FRAC

    def same_colour_cover(g: GatedLayer, f: int, hidden_only: bool = False) -> bool:
        # A built layer the abstract cannot tell apart from this one (dE00 < VIS_DE00_MIN)
        # covers its footprint in the ID pass: G-3's static orange rect lies under two orange
        # movers whose state masks were carved around it, so the state shows no occluder while
        # the render (solid movers) legitimately hides it. ``hidden_only`` tests just the part
        # of the footprint the layer's own pass does not show (a partly covered frame).
        hm = homs[g.id]
        sm = layer_mask(g.layer, f)
        if hm is None or sm is None or u.idpass is None or g.col is None:
            return False
        if f >= u.idpass.frames:
            return False
        warped = warp_state_quarter(sm, hm, width, height, u.idpass.wq, u.idpass.hq)
        if hidden_only:
            warped &= ~u.idpass.mask(f, g.col)
        if not warped.any():
            return False
        target = rgb_to_lab(np.array(g.layer.rgb, dtype=np.float64))
        cover = np.zeros_like(warped)
        for c, pid in enumerate(u.idpass.pass_index.tolist()):
            if c == g.col or u.idpass.count[f, c] == 0 or int(pid) not in pass_rgb:
                continue
            if float(delta_e00(rgb_to_lab(pass_rgb[int(pid)]), target)) < VIS_DE00_MIN:
                cover |= u.idpass.mask(f, c)
        return float(cover[warped].mean()) >= OCCLUDED_FRAC

    # v2: predicted visibility of every footprint (geometry.npz OBB hulls + state cover) --
    # the frame filter of the model: gates and the ``predicted_visible_frames`` every record
    # carries (gate design §3.6).
    vis_pred: Any = None
    if v2:
        hq_, wq_ = (
            (u.idpass.hq, u.idpass.wq)
            if u.idpass is not None
            else (math.ceil(height / QUARTER), math.ceil(width / QUARTER))
        )
        cover_fn = (
            glue.state_cover_fn(u, layers, raw_layers, gated, homs, width, height, hq_, wq_)
            if u.geometry is not None
            else None
        )
        vis_pred = glue.visibility_for(u, gated, cover_fn, hq_, wq_, n_frames)

    for g in gated:
        base = {"layer": g.id, "pass_index": g.binding.get("pass_index"), "archetype": g.archetype}
        model = g.build == "model"
        # v3: the footprint channel, not the build kind, decides how position and presence are
        # read. On a v2 plan without ``--v3`` only ``model:`` bindings carry one, so this is
        # exactly today's routing there.
        fp_chan = g.footprint_pass is not None
        idp, col = chan(g)
        if idp is None or col is None:
            if model:
                why = (
                    real.GEOMETRY_MISSING if u.geometry is None else "pass absent from geometry.npz"
                )
            else:
                why = missing_input or "pass_index absent from idpass"
            presence_layers.append(entry("FAIL", None, PRESENCE_MIN_AGREE, ">=", **base, note=why))
            placement_layers.append(entry("FAIL", None, place_thr, "<=", **base, note=why))
            continue
        assert idp is not None
        id_present = np.zeros(n_frames, dtype=bool)
        t_id = min(n_frames, idp.frames)
        id_present[:t_id] = idp.count[:t_id, col] > 0
        mismatched = np.nonzero(id_present != g.layer.present)[0]
        # Occlusion is state (or same-colour render) evidence, so it is checked on every
        # mismatched frame: G-131's red corner dots sit under blue dots for 27 of 60 frames,
        # past the 25 % cap that bounds the weaker sub-resolution excuse.
        excused_occluded = [
            int(f)
            for f in mismatched
            if g.layer.present[f]
            and (occluded(g, int(f)) or (not fp_chan and same_colour_cover(g, int(f))))
        ]
        rest = [int(f) for f in mismatched if int(f) not in excused_occluded]
        # Hidden behind another BUILT object in the render, whatever its abstract colour. The
        # abstract can show a layer that the natural staging legitimately buries for a moment
        # (G-136's answer ring over the dot it circles), but a layer the render hides for much
        # of its life is buried, not occluded, so the excuse is capped.
        n_present = int(g.layer.present.sum())
        excused_render: list[int] = []
        if n_present and not fp_chan and len(rest) <= max(2, RENDER_OCCLUDED_MAX_FRAC * n_present):
            excused_render = [f for f in rest if g.layer.present[f] and render_cover(g, f)]
            rest = [f for f in rest if f not in excused_render]
        excused_small: list[int] = []
        present_idx = np.nonzero(g.layer.present)[0]
        never_resolvable = len(present_idx) > 0 and all(
            projected_area(g, int(f)) < PRESENCE_MIN_AREA_PX
            or projected_thickness(g, int(f)) < PRESENCE_MIN_THICKNESS_PX
            for f in present_idx
        )
        if never_resolvable:
            # Below the ID pass's resolution on every frame it exists (G-45/00000's 38 x 1 px
            # wall sliver, 0.82 px tall on screen, absent on all 61 frames; its 6 px sliver
            # behind tall walls): no frame of it is evidence either way.
            excused_small = [f for f in rest if g.layer.present[f]]
        elif len(rest) <= max(2, PRESENCE_EXCUSE_MAX_FRAC * n_frames):
            # Below the pass's resolution: under 12 px projected, or thinner than one pixel
            # (O-75's draining column ends as a 33 x 1 px sliver, 0.82 px tall on screen, that
            # a pixel-centre object pass legitimately misses on 16 of 66 frames).
            excused_small = [
                f
                for f in rest
                if g.layer.present[f]
                and (
                    projected_area(g, f) < PRESENCE_MIN_AREA_PX
                    or projected_thickness(g, f) < PRESENCE_MIN_THICKNESS_PX
                )
            ]
        unexcused = [f for f in rest if f not in excused_small]
        agree = 1.0 - len(unexcused) / n_frames if n_frames else 0.0
        value = agree
        extra: dict[str, Any] = {}
        if fp_chan:
            # Second read (gate design §3.2): on every frame the footprint exists and the
            # geometry predicts visible, the OBJECT pass must hold >= MODEL_PRESENCE_MIN_PX
            # inside footprint ∪ OBB hull -- a model that never rendered reads absent here
            # while its footprint is fine. The 25 % render-occlusion excuse is replaced by the
            # predicted occlusion above.
            if u.idpass is None:
                read: dict[str, Any] = {
                    "agree": 0.0,
                    "frames_read": 0,
                    "note": "idpass.npz missing",
                }
            else:
                read = glue.model_object_read(g, id_present, u, vis_pred, n_frames)
            value = min(agree, float(read["agree"]))
            extra = {"footprint_agree": _round(agree), "object_read": read}
        presence_layers.append(
            entry(
                "PASS" if value >= PRESENCE_MIN_AGREE else "FAIL",
                _round(value),
                PRESENCE_MIN_AGREE,
                ">=",
                **base,
                state_frames=int(g.layer.present.sum()),
                idpass_frames=int(id_present.sum()),
                disagree_frames=unexcused[:20],
                excused_occluded_frames=excused_occluded[:20],
                excused_render_occluded_frames=excused_render[:20],
                excused_subresolution_frames=excused_small[:20],
                idpass_frame_count=idp.frames,
                **extra,
            )
        )
        hm = homs[g.id]
        if hm is None:
            placement_layers.append(entry("FAIL", None, place_thr, "<=", **base, note=camera_error))
            continue
        co_present = np.nonzero(id_present & g.layer.present)[0]
        # A frame where the ABSTRACT's own footprint has momentarily collapsed below the
        # measurable size carries no position: the state holds a handful of pixels and its
        # centroid is a coin toss, while the render shows the object at whatever size it was
        # built. This is the birth frame of every growing mark -- G-221/00000's outline is a
        # 16 px seed at f44 (11 px projected) whose centroid is 207 px from the ID pass's,
        # against a 2.2 px median over the other 40 frames; G-212/00000's t1 reads 52.8 px at
        # f22 off a 13 px seed against a 1.3 px median. ``colour``, ``silhouette`` and
        # ``visibility`` already drop sub-measurable frames; placement was the one content gate
        # reading them, and its max-over-frames rule turned one into a FAIL.
        # A layer that is tiny THROUGHOUT is not a transient: O-27/00000's 23 px scatter of
        # 1 px dots is its normal size, so it stays gated and the speck rule places it.
        areas = {int(f): projected_area(g, int(f)) for f in co_present}
        typical = float(np.median(list(areas.values()))) if areas else 0.0
        both = np.array(
            [
                f
                for f in co_present
                if areas[int(f)] >= MIN_MEASURABLE_AREA_PX
                or areas[int(f)] >= PARTIAL_AREA_FRAC * typical
            ],
            dtype=int,
        )
        unmeasurable = int(len(co_present) - len(both))
        if len(both) == 0:
            placement_layers.append(
                entry(
                    "SKIP",
                    None,
                    _round(place_thr),
                    "<=",
                    **base,
                    unmeasurable_frames=unmeasurable,
                    note=(
                        "no co-present frames (presence carries it)"
                        if len(co_present) == 0
                        else subresolution_note
                    ),
                )
            )
            continue
        px, py = apply_homography(hm, g.layer.cx[both], g.layer.cy[both])
        err = np.hypot(px - idp.centroid[both, col, 0], py - idp.centroid[both, col, 1])
        scale = np.array([area_scale(hm, g.layer.cx[f], g.layer.cy[f]) for f in both])
        expected = g.layer.area[both] * scale
        partial = idp.count[both, col] < PARTIAL_AREA_FRAC * expected
        visible_recentred = 0
        covered_recentred = 0
        partial_boxed = 0
        speck = np.zeros(len(both), dtype=bool)
        axis_frames = 0
        for i, f in enumerate(both):
            # Along a long thin stroke the centroid is ill-conditioned: which pixel centres a
            # 2.3 px line covers alternates between 2 and 3 rows along a sub-pixel slope, so
            # G-189's full-width 1024 x 3 px rail read 33.7 px off on all 50 frames with its ID
            # box within 1.5 px of the projected state box. For such a layer the box edges
            # (the stroke's end points and its offset) are the placement; a displaced stroke
            # moves both.
            if err[i] <= place_thr or partial[i]:
                continue
            box = layer_bbox(g.layer, int(f))
            if box is None:
                continue
            long_side = max(box[2] - box[0], box[3] - box[1]) + 1.0
            short_side = min(box[2] - box[0], box[3] - box[1]) + 1.0
            if long_side < STROKE_MIN_ASPECT * short_side:
                continue
            if short_side * math.sqrt(max(scale[i], 0.0)) > SIL_MIN_THICKNESS_PX:
                continue
            bx, by = apply_homography(
                hm,
                np.array([box[0], box[2], box[2], box[0]], dtype=np.float64),
                np.array([box[1], box[1], box[3], box[3]], dtype=np.float64),
            )
            ib = idp.bbox[f, col]
            box_err = max(
                abs(float(ib[0]) - float(bx.min())),
                abs(float(ib[1]) - float(by.min())),
                abs(float(ib[2]) - float(bx.max())),
                abs(float(ib[3]) - float(by.max())),
            )
            if box_err < err[i]:
                err[i] = box_err
                axis_frames += 1
        for i, f in enumerate(both):
            # A layer partly hidden in the abstract shows only its uncovered part: a bar
            # sweeping over G-21's shapes (more than half hidden), or G-240's static border
            # revealed stroke by stroke as the shape-coloured track over it shrinks (50-99 %
            # shown, full-mask centroid 35-60 px from the drawn part). The expectation is then
            # either the whole layer (the render drew it on top) or its visible part (the
            # render kept the abstract's paint order); the nearer one is the error, and a wrong
            # placement matches neither. Only frames past the bar pay for the extra masks.
            if not partial[i] and err[i] <= place_thr:
                continue
            centre = visible_centroid(g.layer, int(f))
            if centre is None and idp.count[f, col] >= PRESENCE_MIN_AREA_PX:
                continue  # hidden in the abstract yet shown: the full-mask error stands
            tiny_id = idp.count[f, col] < PRESENCE_MIN_AREA_PX
            if tiny_id and (centre is None or centre[2] * scale[i] < MIN_MEASURABLE_AREA_PX):
                # A speck in both: G-273's settled cube wholly hidden behind the headspace
                # and liquid while it falls, one ID pixel leaking; G-240's border hidden but
                # for 2 px under the shrinking track,
                # or O-27's 23 px scatter of 1 px dots (33 x 21 px box) of which the ID pass
                # resolves one pixel. A handful of pixels cannot carry a centroid, but they must
                # still lie on the layer: the error is the distance to its projected box.
                boxed = box_distance(g, int(f))
                if boxed is not None:
                    err[i] = boxed
                    speck[i] = True
                    continue
            if partial[i]:
                # The render hides most of the layer, and it need not hide the same part the
                # abstract does -- a 3D prop occludes by depth, the abstract by paint order.
                # The sliver that shows carries no centroid, but it must lie ON the layer, so
                # the box rule that already covers specks covers it too: G-140/00000's marker
                # shows 87-660 px of an expected 3619 and reads 125-133 px off the full-mask
                # centroid on 20 frames, with its ID centroid INSIDE the projected box on every
                # one of them (box distance 0.0). A displaced layer's centroid leaves the box.
                boxed = box_distance(g, int(f))
                if boxed is not None and boxed < err[i]:
                    err[i] = boxed
                    partial_boxed += 1
                    if err[i] <= place_thr:
                        continue
            if centre is None:
                continue
            qx, qy = apply_homography(hm, np.array([centre[0]]), np.array([centre[1]]))
            visible_err = math.hypot(
                float(qx[0]) - float(idp.centroid[f, col, 0]),
                float(qy[0]) - float(idp.centroid[f, col, 1]),
            )
            if partial[i]:
                err[i] = min(float(err[i]), visible_err)
                visible_recentred += 1
            elif visible_err < err[i]:
                err[i] = visible_err
                covered_recentred += 1
        over = err > place_thr
        bad_full = int((over & ~partial).sum())
        bad_partial = int((over & partial).sum())
        allowed_partial = math.floor(PARTIAL_BAD_MAX_FRAC * len(both))
        ok = bad_full == 0 and bad_partial <= allowed_partial
        worst = int(np.argmax(err))
        # ------------------------------------------------ v3 read 2: the pixel read
        # Read 1 above ties the ENGINE's transform to the PLAN's (geometry vs state, no pixels
        # in it), which is the answer. It cannot see a body that rendered somewhere other than
        # where its own geometry says. Read 2 closes that: the ID-pass centroid against the
        # PREDICTED rendered centroid -- the centroid of the projected OBB hull, which is where
        # a correctly built body's silhouette centroid actually lands. A handle, a spout or a
        # tilted top face shifts both by the same amount, so an asymmetric body cancels on both
        # sides; a displaced one does not (GATE-ADAPTATION §2.3).
        pixel_read: dict[str, Any] = {}
        if v3 and fp_chan and u.idpass is not None and g.col is not None and u.geometry is not None:
            geom = u.geometry
            errs2: list[float] = []
            frames2: list[int] = []
            partial_at = {int(both[i]) for i in range(len(both)) if partial[i]}
            obj_area = {
                int(f): float(u.idpass.count[int(f), g.col])
                for f in both.tolist()
                if int(f) < u.idpass.frames
            }
            live = [a for a in obj_area.values() if a > 0]
            obj_typical = float(np.median(live)) if live else 0.0
            for f in both.tolist():
                if f >= u.idpass.frames or u.idpass.count[f, g.col] <= 0:
                    continue
                # The render hides most of the layer: the sliver that shows carries no centroid,
                # exactly as read 1's ``partial`` rule already says. Read 1 measures that on the
                # channel it reads, which for a footprint binding is the UNTOUCHED footprint, so
                # read 2 has to test the object pass itself.
                if f in partial_at or (
                    obj_typical and obj_area.get(int(f), 0.0) < PARTIAL_AREA_FRAC * obj_typical
                ):
                    continue
                hull = geom.hull(f, g.geom_col) if g.geom_col is not None else None
                if hull is None:
                    continue
                hull_full = real.raster_full(hull, geom.width, geom.height)
                ys, xs = np.nonzero(hull_full)
                if len(xs) == 0:
                    continue
                errs2.append(
                    math.hypot(
                        float(u.idpass.centroid[f, g.col, 0]) - float(xs.mean()),
                        float(u.idpass.centroid[f, g.col, 1]) - float(ys.mean()),
                    )
                )
                frames2.append(int(f))
            if errs2:
                a2 = np.array(errs2)
                bad2 = int((a2 > place_thr).sum())
                allowed2 = math.floor(PARTIAL_BAD_MAX_FRAC * len(a2))
                ok2 = bad2 <= allowed2
                pixel_read = {
                    "pixel_read": {
                        "value": _round(float(a2.max()), 3),
                        "median_err_px": _round(float(np.median(a2)), 3),
                        "threshold": _round(place_thr, 3),
                        "frames": len(a2),
                        "frames_over": bad2,
                        "frames_over_allowed": allowed2,
                        "worst_frame": frames2[int(np.argmax(a2))],
                        "status": "PASS" if ok2 else "FAIL",
                        "rule": "ID centroid vs the centroid of the projected OBB hull "
                        "(the predicted rendered centroid): an asymmetric body cancels",
                    }
                }
                ok = ok and ok2
            else:
                pixel_read = {
                    "pixel_read": {
                        "status": "SKIP",
                        "value": None,
                        "note": "no frame with both an ID region and an OBB hull",
                    }
                }
        placement_layers.append(
            entry(
                "PASS" if ok else "FAIL",
                _round(float(err.max()), 3),
                _round(place_thr, 3),
                "<=",
                **base,
                **pixel_read,
                p95_err_px=_round(float(np.percentile(err, 95)), 3),
                median_err_px=_round(float(np.median(err)), 3),
                frames=int(len(both)),
                frames_over=bad_full,
                partial_frames=int(partial.sum()),
                partial_frames_recentred=visible_recentred,
                covered_frames_recentred=covered_recentred,
                speck_frames_boxed=int(speck.sum()),
                stroke_frames_boxed=axis_frames,
                partial_frames_boxed=partial_boxed,
                unmeasurable_frames=unmeasurable,
                partial_frames_over=bad_partial,
                partial_over_allowed=allowed_partial,
                worst_frame=int(both[worst]),
            )
        )
    hard["placement"] = aggregate(placement_layers, "<=", note=f"gated layers: {gated_rule}")
    hard["presence"] = aggregate(presence_layers, ">=")

    # ------------------------------------------------ silhouette, colour, visibility
    sil_layers: list[dict[str, Any]] = []
    col_layers: list[dict[str, Any]] = []
    vis_layers: list[dict[str, Any]] = []
    albedo_ok: dict[str, bool | None] = {}  # v2 model: bindings, from DiffCol
    label_cache: dict[int, np.ndarray] = {}
    abstract_cache: dict[int, np.ndarray] | None = None

    def abstract_frames() -> dict[int, np.ndarray]:
        # Sampled frames of the bench item's own clip (``state.source``), the reference a
        # natural re-staging is a twin of. Decoded once; an unreadable or missing source
        # yields {} and the mark test keeps its absolute rule.
        nonlocal abstract_cache
        if abstract_cache is None:
            abstract_cache = {}
            path = abstract_source(u.state)
            if path is not None:
                for i, frame in enumerate(iter_video(path)):
                    if i in kept and frame.shape[0] == height and frame.shape[1] == width:
                        abstract_cache[i] = frame
        return abstract_cache

    def abstract_same_colour(g: GatedLayer, f: int) -> np.ndarray | None:
        # The abstract's analogue of ``same_colour_cells``: state layers the abstract paints in
        # a colour it cannot tell from this one, which the ring test excludes on both sides.
        target = rgb_to_lab(np.array(g.layer.frame_rgb[f], dtype=np.float64))
        same = np.zeros((height, width), dtype=bool)
        for other in layers.values():
            if other.id == g.id or not other.present[f]:
                continue
            if float(delta_e00(rgb_to_lab(np.array(other.rgb, dtype=np.float64)), target)) >= (
                VIS_DE00_MIN
            ):
                continue
            m = layer_mask(other, f)
            if m is not None:
                same |= m
        return same if same.any() else None

    def labels_at(f: int) -> np.ndarray:
        # Quarter-resolution label map of every bound pass (later columns win on overlap).
        if f not in label_cache:
            assert u.idpass is not None
            lab = np.zeros((u.idpass.hq, u.idpass.wq), dtype=np.int32)
            for c, pid in enumerate(u.idpass.pass_index.tolist()):
                if f < u.idpass.frames and u.idpass.count[f, c] > 0:
                    lab[u.idpass.mask(f, c)] = int(pid)
            label_cache[f] = lab
        return label_cache[f]

    def layer_is_body(layer: StateLayer) -> bool:
        # A filled body is never a thin mark, whatever its class or presentation says
        # (presentation.filled_body; G-3/00001's 124 px square recovered as a 2.82 px polyline).
        if layer.kind == "static":
            raw = raw_layers.get(layer.id) or {}
            samples = [(raw.get("bbox"), raw.get("area"))]
        else:
            samples = [(e.get("bbox"), e.get("area")) for e in layer.entries.values()]
        return pr.filled_body(samples, max(width, height))

    def same_colour_cells(g: GatedLayer, f: int) -> np.ndarray | None:
        # Pixels of every OTHER built pass whose abstract colour is the mark's own (dE00 <
        # VIS_DE00_MIN), as the ring test excludes them: the abstract shows no edge there either.
        # G-240/00001's shape-coloured rim tracks lie on the shape they border, so half of their
        # neighbours were the shape itself.
        own = int(g.binding.get("pass_index") or 0)
        labels = labels_at(f)
        target = rgb_to_lab(np.array(g.layer.frame_rgb[f], dtype=np.float64))
        same = np.zeros(labels.shape, dtype=bool)
        for pid in np.unique(labels).tolist():
            if not pid or pid == own or int(pid) not in pass_rgb:
                continue
            if float(delta_e00(rgb_to_lab(pass_rgb[int(pid)]), target)) < VIS_DE00_MIN:
                same |= labels == pid
        if not same.any():
            return None
        return upsample_quarter(same, height, width)

    for g in gated:
        base = {"layer": g.id, "pass_index": g.binding.get("pass_index"), "archetype": g.archetype}
        model = g.build == "model"
        # D2: a ``proc:`` solid's widest band IS its footprint, so it keeps the exact bar --
        # true for wave-0 primitives, false for a teapot, a jug, a bowling pin or a domino with
        # a brass pin. v3 (GATE-ADAPTATION §3.3, §5.5) makes the bar DECLARED wherever the
        # object's descriptor states a footprint IoU for this view: ``max(SILHOUETTE_MIN,
        # declared - 0.10)``. The bar follows the object instead of the object following the
        # bar, and an overclaimed descriptor is held to its own claim.
        sil_thr = (
            SILHOUETTE_MIN_EXACT
            if g.archetype in EXACT_FOOTPRINT_ARCHETYPES or g.build == "proc"
            else SILHOUETTE_MIN
        )
        sil_declared = None
        if v3:
            sil_declared = ((g.expected or {}).get("silhouette") or {}).get("value")
            if isinstance(sil_declared, (int, float)):
                sil_thr = max(SILHOUETTE_MIN, float(sil_declared) - SILHOUETTE_DECLARED_MARGIN)
        rule = g.colour_rule
        presentation = g.binding.get("presentation") or {}
        target_lab = rgb_to_lab(np.array(g.layer.rgb, dtype=np.float64))
        achromatic = rule == "keep_hue" and math.hypot(target_lab[1], target_lab[2]) < (
            ACHROMATIC_TARGET_CHROMA
        )
        if achromatic:
            col_thr, mode = ACHROMATIC_MAX_CHROMA, "achromatic_chroma"
        elif rule == "keep_exact":
            col_thr, mode = DE00_MAX_EXACT, "delta_e00"
        else:
            col_thr, mode = HUE_MAX_DEG, "hue_deg"
        if missing_input or g.col is None:
            why = missing_input or "pass_index absent from idpass"
            sil_layers.append(entry("FAIL", None, sil_thr, ">=", **base, note=why))
            if rule in ("keep_exact", "keep_hue"):
                col_layers.append(
                    entry("FAIL", None, col_thr, "<=", **base, rule=rule, mode=mode, note=why)
                )
            vis_layers.append(entry("FAIL", None, VIS_MIN_FRAC, ">=", **base, note=why))
            continue
        assert u.idpass is not None
        frames_here = [
            f
            for f in sorted(kept)
            if g.layer.present[f] and f < u.idpass.frames and u.idpass.count[f, g.col] > 0
        ]
        measurable = [f for f in frames_here if projected_area(g, f) >= MIN_MEASURABLE_AREA_PX]
        subres_note = subresolution_note
        hm = homs[g.id]
        hidden_frames = 0
        if v2 and (model or g.body_test) and vis_pred is not None:
            # Frames the geometry predicts at least half hidden are not evidence (gate design
            # §3.6); for models this replaces the v1 25 % render-occlusion excuse.
            pid_ = int(g.binding.get("pass_index") or 0)
            kept_frames = [f for f in measurable if vis_pred.is_visible(pid_, f)]
            hidden_frames = len(measurable) - len(kept_frames)
            measurable = kept_frames
        g.frames_read = list(measurable)
        material_frames_missing = 0
        colourable_shares: list[float] = []
        albedo_dists: list[float] = []
        albedo_frames: list[int] = []

        # silhouette (quarter resolution, centroid-aligned)
        ious: list[float] = []
        tolerant = False
        too_thin = 0
        covered_frames = 0
        static_warp: np.ndarray | None = None
        if hm is None:
            sil_layers.append(entry("FAIL", None, sil_thr, ">=", **base, note=camera_error))
        elif model:
            # A car is not a rectangle and the answer never depended on it being one:
            # embodiment carries shape for a model (SPEC §4.1). A ``proc:`` solid IS built from
            # the state, so under v3 its silhouette stays measured -- as a REPORT, against the
            # bar its own descriptor declares (GATE-ADAPTATION §3.3), never the constant 0.75.
            sil_layers.append(
                entry("SKIP", None, sil_thr, ">=", **base, note=real.SILHOUETTE_SKIP_NOTE)
            )
        else:
            thin_layer = (
                g.layer.thickness_px is not None and g.layer.thickness_px < SIL_MIN_THICKNESS_PX
            )
            for f in measurable:
                if g.layer.kind == "static" and static_warp is not None:
                    warped = static_warp
                else:
                    sm = layer_mask(g.layer, f)
                    if sm is None:
                        continue
                    warped = warp_state_quarter(sm, hm, width, height, u.idpass.wq, u.idpass.hq)
                    if g.layer.kind == "static":
                        static_warp = warped
                if thin_layer or warped.sum() < SIL_MIN_CELLS:
                    too_thin += 1
                    continue
                idm = u.idpass.mask(f, g.col)
                if idm[warped].mean() < PARTIAL_AREA_FRAC and (
                    occluded(g, f) or same_colour_cover(g, f, hidden_only=True)
                ):
                    covered_frames += 1  # mostly hidden behind another layer: no silhouette
                    continue
                if not idm.any():
                    ious.append(0.0)
                    continue
                ys, xs = np.nonzero(warped)
                iy, ix = np.nonzero(idm)
                shift = np.float32([[1, 0, xs.mean() - ix.mean()], [0, 1, ys.mean() - iy.mean()]])
                aligned = (
                    cv2.warpAffine(
                        idm.astype(np.float32),
                        shift,
                        (u.idpass.wq, u.idpass.hq),
                        flags=cv2.INTER_LINEAR,
                    )
                    >= 0.5
                )
                if warped.sum() < THIN_AREA_CELLS:
                    tolerant = True
                    k3 = np.ones((3, 3), np.uint8)
                    warped = cv2.dilate(warped.astype(np.uint8), k3).astype(bool)
                    aligned = cv2.dilate(aligned.astype(np.uint8), k3).astype(bool)
                union = (warped | aligned).sum()
                ious.append(float((warped & aligned).sum() / union) if union else 0.0)
            if not frames_here:
                sil_layers.append(
                    entry("SKIP", None, sil_thr, ">=", **base, note="no co-present sampled frames")
                )
            elif not ious and (too_thin or not measurable):
                note = (
                    subres_note
                    if not measurable
                    else f"thinner than the quarter-resolution ID pass resolves "
                    f"(< {SIL_MIN_CELLS} cells or < {SIL_MIN_THICKNESS_PX} px thick)"
                )
                sil_layers.append(entry("SKIP", None, sil_thr, ">=", **base, note=note))
            elif not ious:
                sil_layers.append(
                    entry("FAIL", None, sil_thr, ">=", **base, note="state mask unavailable")
                )
            else:
                mean_iou = float(np.mean(ious))
                sil_layers.append(
                    entry(
                        "PASS" if mean_iou >= sil_thr else "FAIL",
                        _round(mean_iou),
                        sil_thr,
                        ">=",
                        **base,
                        **({"declared_iou": _round(sil_declared)} if sil_declared else {}),
                        min_iou=_round(min(ious)),
                        frames=len(ious),
                        covered_frames_skipped=covered_frames,
                        tolerant_small=tolerant,
                    )
                )

        # colour + visibility: pixels are the ID region intersected with the projected state
        # footprint, so blocky quarter masks and thin marks measure the object, not its ground.
        dists: list[float] = []
        bleed_dists: list[float] = []  # achromatic only: after neighbour chroma bleed removal
        colour_pixels = 0
        colour_covered = 0
        colour_tried = 0
        vis_flags: list[bool] = []
        webers: list[float] = []
        des: list[float] = []
        no_contrast = 0
        margin = VIS_RING_PX + VIS_GAP_PX + QUARTER + 2
        for f in measurable:
            frame = kept[f]
            bx0, by0, bx1, by1 = (int(v) for v in u.idpass.bbox[f, g.col])
            if bx1 < bx0 or by1 < by0:
                continue
            x0, y0 = max(0, bx0 - margin), max(0, by0 - margin)
            x1, y1 = min(width, bx1 + 1 + margin), min(height, by1 + 1 + margin)
            cw, ch = x1 - x0, y1 - y0
            mq = u.idpass.mask(f, g.col)
            if mq.any():
                id_region = cv2.dilate(
                    upsample_quarter(mq, height, width)[y0:y1, x0:x1].astype(np.uint8),
                    _kernel(QUARTER // 2),
                ).astype(bool)
            else:
                id_region = np.zeros((ch, cw), dtype=bool)
                id_region[by0 - y0 : by1 + 1 - y0, bx0 - x0 : bx1 + 1 - x0] = True
            footprint = None
            sm = layer_mask(g.layer, f) if hm is not None else None
            if sm is not None:
                shift_m = np.array([[1.0, 0.0, -x0], [0.0, 1.0, -y0], [0.0, 0.0, 1.0]])
                footprint = (
                    cv2.warpPerspective(
                        sm.astype(np.uint8), shift_m @ hm, (cw, ch), flags=cv2.INTER_NEAREST
                    )
                    > 0
                )
            if model:
                # Material channel (SPEC §4.1): the colourable materials' pass inside the
                # object mask, eroded one cell so edge mixing never enters the read; tyres,
                # glass and chrome (trim, material index 0) never do either.
                mm = real.material_mask_q(u.matpass, f, int(g.binding.get("pass_index") or 0))
                if mm is None:
                    material_frames_missing += 1
                    continue
                body_q = mm & mq
                colourable_shares.append(float(body_q.sum()) / float(mq.sum()) if mq.any() else 0.0)
                core_q = cv2.erode(
                    body_q.astype(np.uint8), _kernel(real.MATERIAL_ERODE_CELLS)
                ).astype(bool)
                core_q = core_q if core_q.any() else body_q
                obj = upsample_quarter(core_q, height, width)[y0:y1, x0:x1]
                own = id_region
            elif footprint is not None and (footprint & id_region).sum() >= COLOUR_MIN_PIXELS:
                obj = footprint & id_region
                own = footprint | id_region
            else:
                obj = cv2.erode(
                    upsample_quarter(mq, height, width)[y0:y1, x0:x1].astype(np.uint8), _kernel(2)
                ).astype(bool)
                own = id_region
            if obj.sum() >= 4 * COLOUR_MIN_PIXELS:
                inner = cv2.erode(obj.astype(np.uint8), _kernel(1)).astype(bool)
                obj = inner if inner.sum() >= COLOUR_MIN_PIXELS else obj
            if obj.sum() < COLOUR_MIN_PIXELS:
                continue
            crop = frame[y0:y1, x0:x1]
            rgb = crop[..., ::-1].astype(np.float64)
            target = g.layer.frame_rgb[f]
            _, t_s, t_v = rgb_to_hsv(target)
            # colour: only where the abstract shows at least half of the layer (G-240's borders
            # under the shape-coloured track that hides them stroke by stroke read that track's
            # colour, chroma 21-23 on a black groove), and never on cells another pass holds.
            colour_frame = True
            if model or u.idpass.count[f, g.col] < COVERED_CHECK_FRAC * projected_area(g, f):
                vis = visible_centroid(g.layer, f)
                own_area = float(g.layer.area[f])
                if vis is None or (own_area > 0 and vis[2] < PARTIAL_AREA_FRAC * own_area):
                    colour_frame = False
                    colour_covered += 1
            # ... and where the RENDER hides most of it: what is left is a rim of quarter cells
            # whose dilated ID region straddles the occluder, so the sample carries the
            # occluder's colour. G-136/00001's white dots read chroma p90 20.9-33.6 against a
            # 3.7-16.6 median because the frames the red answer ring covers them are read too.
            if (
                colour_frame
                and not model
                and u.idpass.count[f, g.col] < PARTIAL_AREA_FRAC * projected_area(g, f)
            ):
                colour_frame = False
                colour_covered += 1
            if rule in ("keep_exact", "keep_hue") and colour_frame:
                colour_tried += 1
                others = upsample_quarter(labels_at(f), height, width)[y0:y1, x0:x1]
                clean = obj & ((others == 0) | (others == int(g.binding.get("pass_index") or 0)))
                pix = rgb[clean] if clean.sum() >= COLOUR_MIN_PIXELS else rgb[obj]
                h, s_, v_ = rgb_to_hsv(pix)
                if achromatic:
                    core = achromatic_core(pix, target)
                    lab = rgb_to_lab(core)
                    dists.append(float(np.median(np.hypot(lab[:, 1], lab[:, 2]))))
                    colour_pixels += len(core)
                    sel = clean if clean.sum() >= COLOUR_MIN_PIXELS else obj
                    lab = rgb_to_lab(achromatic_core(bleed_compensated(rgb, sel, target), target))
                    bleed_dists.append(float(np.median(np.hypot(lab[:, 1], lab[:, 2]))))
                elif rule == "keep_exact":
                    keep = np.ones(len(pix), dtype=bool)
                    if float(t_v) >= 0.12:
                        keep &= v_ >= 0.06
                    if float(t_v) < 0.9:
                        keep &= ~((s_ < 0.12) & (v_ > 0.95))
                    if keep.sum() >= COLOUR_MIN_PIXELS:
                        lab = np.median(rgb_to_lab(pix[keep]), axis=0)
                        dists.append(float(delta_e00(lab, rgb_to_lab(target))))
                        colour_pixels += int(keep.sum())
                else:
                    v_floor = diffuse_val_floor(float(t_v))
                    if g.archetype in EMISSIVE_ARCHETYPES or presentation.get("ink") == "emissive":
                        # A glow's colour lives in bright, pale pixels: no value cap and a lower
                        # saturation floor (hue stays well defined; weights favour saturated).
                        keep = (s_ >= EMISSIVE_MIN_SAT) & (v_ >= v_floor)
                    else:
                        # A bright pixel keeps its hue until a second channel clips: G-206's
                        # red rings read (252, 112, 112) at V 0.99, hue 0.0, and G-219's pastel
                        # decals (219, 249, 225) at V 0.98 — a V <= 0.97 cap left no pixel.
                        second = np.sort(pix, axis=1)[:, 1]
                        keep = (
                            (s_ >= pastel_sat_floor(float(t_s)))
                            & (v_ >= v_floor)
                            & (second < DIFFUSE_CLIP_LEVEL)
                        )
                    if keep.sum() >= COLOUR_MIN_PIXELS:
                        w = s_[keep]
                        ang = np.radians(h[keep])
                        mean_h = math.degrees(
                            math.atan2((w * np.sin(ang)).sum(), (w * np.cos(ang)).sum())
                        )
                        t_h, _, _ = rgb_to_hsv(target)
                        dists.append(hue_distance(mean_h % 360.0, float(t_h)))
                        colour_pixels += int(keep.sum())
                if v3 or model:
                    # v3 (GATE-ADAPTATION §3.1): the albedo read on the SAME pixels, in the
                    # layer's own mode. Under v3 it becomes the gated value and the beauty read
                    # above becomes ``video_value``; under v2 it stays attribution-only.
                    sel_alb = clean if clean.sum() >= COLOUR_MIN_PIXELS else obj
                    ad = glue.albedo_distance(
                        real.diffcol_frame(u.render_dir, f),
                        (y0, y1, x0, x1),
                        sel_alb,
                        target,
                        g.archetype in EMISSIVE_ARCHETYPES or presentation.get("ink") == "emissive",
                        mode,
                    )
                    if ad is not None:
                        albedo_dists.append(ad)
                        albedo_frames.append(int(f))
            if g.body_test:
                continue  # D16: a tall solid takes the body test (below), never the ring test
            # visibility: the ring only counts surroundings whose ABSTRACT colour differs from
            # this layer's, so same-coloured neighbours (no contrast in the abstract either)
            # cannot make an object read as invisible.
            outer = cv2.dilate(own.astype(np.uint8), _kernel(VIS_GAP_PX + VIS_RING_PX)).astype(bool)
            gap = cv2.dilate(own.astype(np.uint8), _kernel(VIS_GAP_PX)).astype(bool)
            ring = outer & ~gap
            ring_labels = upsample_quarter(labels_at(f), height, width)[y0:y1, x0:x1]
            layer_lab = rgb_to_lab(target)
            for pid in np.unique(ring_labels[ring]).tolist():
                abstract_rgb = pass_rgb.get(int(pid), background_rgb) if pid else background_rgb
                if float(delta_e00(rgb_to_lab(abstract_rgb), layer_lab)) < VIS_DE00_MIN:
                    ring &= ring_labels != pid
            if ring.sum() < COLOUR_MIN_PIXELS:
                no_contrast += 1
                continue
            luma = display_luma(crop)
            l_obj, l_ring = float(luma[obj].mean()), float(luma[ring].mean())
            weber = abs(l_obj - l_ring) / max(l_ring, WEBER_FLOOR)
            de = float(
                delta_e00(rgb_to_lab(rgb[obj]).mean(axis=0), rgb_to_lab(rgb[ring]).mean(axis=0))
            )
            webers.append(weber)
            des.append(de)
            vis_flags.append(weber >= VIS_WEBER_MIN or de >= VIS_DE00_MIN)

        # v2 body test (SPEC §4.1, D16): the object mask against true ground beyond its own
        # shadow, OBB hull and every other pass; a frame reads on the per-cell rule OR the
        # body-median rule (a hard key light leaves a lit and a shadowed side).
        body_flags: list[bool] = []
        body_seen: list[dict[str, Any]] = []
        if g.body_test and hm is not None:
            pid_ = int(g.binding.get("pass_index") or 0)
            for f in measurable:
                mq = u.idpass.mask(f, g.col)
                if not mq.any():
                    continue
                labels = labels_at(f)
                support_q = mq | ((labels != 0) & (labels != pid_))
                if u.geometry is not None and g.geom_col is not None:
                    for poly in (
                        u.geometry.shadow_poly(f, g.geom_col),
                        u.geometry.hull(f, g.geom_col),
                    ):
                        if poly is not None:
                            support_q |= real.raster_quarter(
                                poly, width, height, u.idpass.hq, u.idpass.wq
                            )
                support_q = real.grow_cells(support_q, real.BODY_SUPPORT_GROW_CELLS)
                seen = mark_visibility(
                    kept[f],
                    upsample_quarter(mq, height, width),
                    upsample_quarter(support_q, height, width),
                    same_colour_cells(g, f),
                )
                if seen is None:
                    continue
                cells_ok = seen["distinct_fraction"] >= MARK_VIEW_MIN_DISTINCT
                median_ok = (
                    seen["median_rule_delta_l"] >= MARK_VIEW_DELTA_L
                    or seen["median_rule_de00"] >= MARK_VIEW_CHROMA_DE00
                )
                seen["median_rule_used"] = bool(median_ok and not cells_ok)
                body_flags.append(bool(cells_ok or median_ok))
                body_seen.append(seen)

        # Thin answer marks: legible at viewing scale against both sides (mark_visibility). Runs
        # for a plan's presentation.mark and, for plans without presentation, for any
        # answer-bearing decal ring/line -- the production G-219/00003 d1 ring was one.
        mark_flags: list[bool] = []
        mark_values: list[float] = []
        mark_chroma: list[float] = []
        mark_coverage: list[float] = []
        ref_flags: list[bool] = []
        is_mark = (
            bool(presentation.get("mark"))
            or (
                g.binding.get("answer_bearing") is True
                and g.archetype in MARK_DECAL_ARCHETYPES
                and str(g.binding.get("shape_class") or g.layer.shape_class) in MARK_SHAPE_CLASSES
            )
        ) and not layer_is_body(g.layer)
        if is_mark and hm is not None:
            spread = int(presentation.get("grow_px") or 0) + int(
                ((presentation.get("halo") or {}).get("px")) or 0
            )
            merged = [layers[c] for c in presentation.get("merge_absorbed") or [] if c in layers]
            for f in measurable:
                sm = layer_mask(g.layer, f)
                if sm is None or not sm.any() or u.idpass.count[f, g.col] <= 0:
                    continue
                support_state = sm.copy()
                for child in merged:
                    if child.present[f]:
                        cm = layer_mask(child, f)
                        if cm is not None:
                            support_state |= cm
                mark_full = (
                    cv2.warpPerspective(
                        sm.astype(np.uint8), hm, (width, height), flags=cv2.INTER_NEAREST
                    )
                    > 0
                )
                support_full = (
                    cv2.warpPerspective(
                        support_state.astype(np.uint8), hm, (width, height), flags=cv2.INTER_NEAREST
                    )
                    > 0
                )
                if spread:
                    support_full = cv2.dilate(
                        support_full.astype(np.uint8), _kernel(spread + 1)
                    ).astype(bool)
                # Only where the ID pass puts the mark: a displaced mark is placement's defect,
                # not an invisible one.
                id_full = cv2.dilate(
                    upsample_quarter(u.idpass.mask(f, g.col), height, width).astype(np.uint8),
                    _kernel(QUARTER // 2),
                ).astype(bool)
                on_id = mark_full & id_full
                if on_id.sum() < PARTIAL_AREA_FRAC * mark_full.sum():
                    continue  # the mark is not where the state has it: placement's defect
                mark_full = on_id
                seen = mark_visibility(
                    kept[f], mark_full, support_full | id_full, same_colour_cells(g, f)
                )
                if seen is None:
                    continue
                reference = abstract_frames().get(f)
                if reference is not None:
                    ref = mark_visibility(reference, sm, support_state, abstract_same_colour(g, f))
                    if ref is not None:
                        ref_flags.append(ref["distinct_fraction"] >= MARK_VIEW_MIN_DISTINCT)
                mark_values.append(seen["median_delta_l"])
                mark_chroma.append(seen["median_de00"])
                mark_coverage.append(seen["median_coverage"])
                mark_flags.append(seen["distinct_fraction"] >= MARK_VIEW_MIN_DISTINCT)

        stroke_px = None
        layer_frames = np.nonzero(g.layer.present)[0]
        if g.layer.thickness_px is not None and hm is not None and len(layer_frames):
            f0 = int(layer_frames[len(layer_frames) // 2])
            cx0 = float(g.layer.cx[f0]) if np.isfinite(g.layer.cx[f0]) else width / 2.0
            cy0 = float(g.layer.cy[f0]) if np.isfinite(g.layer.cy[f0]) else height / 2.0
            thickness = float(g.layer.thickness_px)
            if presentation.get("mark") or presentation.get("grow_px"):
                # The engine laid the stroke at its presented width.
                thickness = max(
                    thickness,
                    float(presentation.get("stroke_px") or 0.0)
                    + 2.0 * float(presentation.get("grow_px") or 0.0),
                )
            stroke_px = thickness * math.sqrt(max(area_scale(hm, cx0, cy0), 0.0))
        if rule in ("keep_exact", "keep_hue"):
            if stroke_px is not None and stroke_px < COLOUR_MIN_STROKE_PX:
                # A 1 px rim or sliver has no pixel of its own colour after the pixel filter
                # (G-45's rims read 173 deg on 6-17 px of their neighbours); placement and
                # presence still gate it, as silhouette already skips thin layers.
                col_layers.append(
                    entry(
                        "SKIP",
                        None,
                        col_thr,
                        "<=",
                        **base,
                        rule=rule,
                        mode=mode,
                        stroke_px=_round(stroke_px, 3),
                        note=f"thinner than a measurable stroke ({COLOUR_MIN_STROKE_PX} px)",
                    )
                )
            elif not frames_here or not measurable:
                col_layers.append(
                    entry(
                        "SKIP",
                        None,
                        col_thr,
                        "<=",
                        **base,
                        rule=rule,
                        mode=mode,
                        note="no co-present sampled frames" if not frames_here else subres_note,
                    )
                )
            elif model and not dists and material_frames_missing:
                col_layers.append(
                    entry(
                        "FAIL",
                        None,
                        col_thr,
                        "<=",
                        **base,
                        rule=rule,
                        mode=mode,
                        note="matpass.npz missing (material channel)",
                    )
                )
            elif not dists and colour_covered and not colour_tried:
                col_layers.append(
                    entry(
                        "SKIP",
                        None,
                        col_thr,
                        "<=",
                        **base,
                        rule=rule,
                        mode=mode,
                        covered_frames_skipped=colour_covered,
                        note="less than half of it shows in the abstract on every measured frame",
                    )
                )
            elif not dists and not albedo_dists:
                # v3 (GATE-ADAPTATION §3.1.5): on the ALBEDO channel there is no lighting to
                # have destroyed a hue, so "no qualifying pixels" means the material is dark or
                # achromatic -- a measurement that could not be taken, not a defect. 55 of the
                # 273 measured colour failures in the corpus carry exactly this note off beauty
                # pixels. Without an AOV the v1/v2 reading stands unchanged.
                starved_albedo = bool(
                    v3 and kept and real.diffcol_frame(u.render_dir, sorted(kept)[0]) is not None
                )
                col_layers.append(
                    entry(
                        "SKIP" if starved_albedo else "FAIL",
                        None,
                        col_thr,
                        "<=",
                        **base,
                        rule=rule,
                        mode=mode,
                        **({"starved": True, "colour_channel": "albedo"} if starved_albedo else {}),
                        note="no diffuse-colour pixels on the albedo (dark or achromatic material)"
                        if starved_albedo
                        else "no diffuse-colour pixels (object lost its colour)",
                    )
                )
            else:
                video_arr = np.array(dists) if dists else None
                channel: dict[str, Any] = {}
                if v3:
                    # The inverse of v2: albedo is the gated value, beauty is the attribution.
                    # A specular sheet, a warm key, an HDRI tint or a view transform moves the
                    # beauty read and not the albedo, and under the owner's rule that is not a
                    # defect -- so it must not be what the answer mark reads.
                    use_albedo = bool(albedo_dists)
                    arr = np.array(albedo_dists) if use_albedo else video_arr
                    channel = {
                        "colour_channel": "albedo" if use_albedo else "video_fallback",
                        "albedo_read_frames": len(albedo_dists),
                        "video_value": None
                        if video_arr is None
                        else _round(
                            max(float(np.percentile(video_arr, 90)), float(video_arr[-1])), 3
                        ),
                        "video_median": None
                        if video_arr is None
                        else _round(float(np.median(video_arr)), 3),
                    }
                else:
                    arr = video_arr
                assert arr is not None
                bleed: dict[str, Any] = {}
                if (
                    not (v3 and channel.get("colour_channel") == "albedo")
                    and achromatic
                    and len(bleed_dists) == len(dists)
                    and stroke_px is not None
                    and stroke_px < BLEED_STROKE_MAX_PX
                ):
                    # A thin achromatic stroke owns no chroma sample: read it without the
                    # chroma its neighbours bleed in (``bleed_compensated``).
                    raw = arr
                    arr = np.array(bleed_dists)
                    bleed = {
                        "bleed_compensated": True,
                        "stroke_px": _round(stroke_px, 3),
                        "raw_value": _round(max(float(np.percentile(raw, 90)), float(raw[-1])), 3),
                    }
                value = max(float(np.percentile(arr, 90)), float(arr[-1]))
                status = "PASS" if value <= col_thr else "FAIL"
                material: dict[str, Any] = {}
                if model:
                    material = glue.material_detail(g, colourable_shares, albedo_dists, col_thr)
                    albedo_ok[g.id] = material.get("albedo_ok")
                    if material.get("colourable_share_ok") is False:
                        status = "FAIL"
                        material["note"] = (
                            "colourable share below half the declared share "
                            "(the hue sits on the wrong pixels or on none)"
                        )
                col_layers.append(
                    entry(
                        status,
                        _round(value, 3),
                        col_thr,
                        "<=",
                        **base,
                        rule=rule,
                        mode=mode,
                        median=_round(float(np.median(arr)), 3),
                        last=_round(float(arr[-1]), 3),
                        frames=len(arr),
                        covered_frames_skipped=colour_covered,
                        pixels=colour_pixels,
                        target_rgb=[int(c) for c in g.layer.rgb],
                        **channel,
                        **bleed,
                        **material,
                    )
                )
        mark_detail: dict[str, Any] = {}
        # A mark the bench item's OWN clip does not show at viewing scale sets no bar for its
        # natural twin: the reference is measured on the same frames and, when it fails, the
        # mark test is dropped and the ring test carries the layer.
        ref_frac = float(np.mean(ref_flags)) if ref_flags else None
        mark_bar = VIS_MIN_FRAC if ref_frac is None else min(VIS_MIN_FRAC, ref_frac)
        if mark_flags:
            mark_frac = float(np.mean(mark_flags))
            mark_detail = {
                "mark_view": {
                    "fraction": _round(mark_frac),
                    "frames": len(mark_flags),
                    "median_delta_l": _round(float(np.median(mark_values)), 3),
                    "median_de00": _round(float(np.median(mark_chroma)), 3),
                    "median_coverage": _round(float(np.median(mark_coverage)), 3),
                    "reference_fraction": None if ref_frac is None else _round(ref_frac),
                    "reference_frames": len(ref_flags),
                    "required_fraction": _round(mark_bar),
                    "rule": {
                        "view_px": MARK_VIEW_PX,
                        "cell_delta_l_min": MARK_VIEW_DELTA_L,
                        "cell_chroma_de00_min": MARK_VIEW_CHROMA_DE00,
                        "neighbour_percentile": MARK_VIEW_NEIGHBOUR_PCT,
                        "min_distinct_cells": MARK_VIEW_MIN_DISTINCT,
                    },
                }
            }
        if g.body_test:
            vis_layers.append(
                glue.body_verdict(
                    g,
                    base,
                    frames_here,
                    measurable,
                    hidden_frames,
                    body_flags,
                    body_seen,
                    subres_note,
                )
            )
        elif not frames_here or not measurable:
            note = "no co-present sampled frames" if not frames_here else subres_note
            vis_layers.append(entry("SKIP", None, VIS_MIN_FRAC, ">=", **base, note=note))
        elif mark_flags and mark_frac < mark_bar:
            # The abstract shows this mark at viewing scale and the render does not: a mark that
            # does not read fails whatever the ring test says.
            vis_layers.append(
                entry(
                    "FAIL",
                    _round(mark_frac),
                    _round(mark_bar),
                    ">=",
                    **base,
                    **mark_detail,
                    note="thin answer mark not legible at viewing scale against both sides",
                )
            )
        elif mark_flags and mark_frac < VIS_MIN_FRAC and not vis_flags:
            # The reference does not show it either and nothing else measured it.
            vis_layers.append(
                entry(
                    "SKIP",
                    None,
                    _round(mark_bar),
                    ">=",
                    **base,
                    **mark_detail,
                    note="the abstract clip does not show this mark at viewing scale either",
                )
            )
        elif mark_flags and mark_frac < VIS_MIN_FRAC:
            # Reference-relaxed: the ring test carries the layer.
            frac = float(np.mean(vis_flags))
            vis_layers.append(
                entry(
                    "PASS" if frac >= VIS_MIN_FRAC else "FAIL",
                    _round(frac),
                    VIS_MIN_FRAC,
                    ">=",
                    **base,
                    median_weber=_round(float(np.median(webers))),
                    median_de00=_round(float(np.median(des)), 3),
                    frames=len(vis_flags),
                    **mark_detail,
                    note="mark bar relaxed: the abstract clip barely shows it either",
                )
            )
        elif not vis_flags and mark_flags:
            vis_layers.append(
                entry("PASS", _round(mark_frac), VIS_MIN_FRAC, ">=", **base, **mark_detail)
            )
        elif not vis_flags and no_contrast:
            vis_layers.append(
                entry(
                    "SKIP",
                    None,
                    VIS_MIN_FRAC,
                    ">=",
                    **base,
                    note="surroundings share the layer's abstract colour (no contrast to keep)",
                )
            )
        elif not vis_flags and is_mark:
            # A thin answer mark must be shown legible; one that yields no pixels is not.
            vis_layers.append(
                entry("FAIL", None, VIS_MIN_FRAC, ">=", **base, note="unmeasurable answer mark")
            )
        elif not vis_flags:
            # No frame isolates 6 object pixels (a 1 px sliver after the pixel filter): the
            # production FAILs with value None (G-219/00002 t28, G-273/00004 t28, G-45/00000 t10,
            # G-223/00004 s6) measured nothing. Placement and presence still gate it.
            vis_layers.append(
                entry(
                    "SKIP",
                    None,
                    VIS_MIN_FRAC,
                    ">=",
                    **base,
                    note="no frame isolates the object's own pixels (sub-resolution)",
                )
            )
        else:
            frac = float(np.mean(vis_flags))
            vis_layers.append(
                entry(
                    "PASS" if frac >= VIS_MIN_FRAC else "FAIL",
                    _round(frac),
                    VIS_MIN_FRAC,
                    ">=",
                    **base,
                    median_weber=_round(float(np.median(webers))),
                    median_de00=_round(float(np.median(des)), 3),
                    frames=len(vis_flags),
                    **mark_detail,
                    per_frame_rule={
                        "weber_min": VIS_WEBER_MIN,
                        "de00_min": VIS_DE00_MIN,
                        "ring_px": VIS_RING_PX,
                        "gap_px": VIS_GAP_PX,
                    },
                )
            )
    hard["silhouette"] = aggregate(sil_layers, ">=")
    colour_gate = aggregate(
        col_layers,
        "<=",
        empty_status="SKIP",
        note="" if col_layers else "no keep_hue/keep_exact gated layers",
    )
    hard["colour"] = colour_gate
    hard["visibility"] = aggregate(vis_layers, ">=")
    appearance: dict[str, dict[str, Any]] = {}
    if v3:
        # GATE-ADAPTATION §1 + the amendment in §3.1: colour does NOT move wholesale to the
        # report. A ``keep_exact`` binding, and a ``keep_hue`` binding the answer depends on,
        # carry the answer in their hue (O-17/O-16/O-52-class families, and 77 of 100 EvalKit
        # evaluators key on colour) -- those stay hard, read off the albedo. Decorative colour
        # (``colour_rule: free``, and ``keep_hue`` on a non-answer layer) becomes a report.
        answer_ids = {g.id for g in gated if g.answer_bearing or g.colour_rule == "keep_exact"}
        answer_col = [r for r in col_layers if r.get("layer") in answer_ids]
        other_col = [r for r in col_layers if r.get("layer") not in answer_ids]
        hard["colour"] = aggregate(
            answer_col,
            "<=",
            empty_status="SKIP",
            note="" if answer_col else "no answer-bearing keep_hue/keep_exact layers",
        )
        appearance["colour_decorative"] = aggregate(
            other_col,
            "<=",
            empty_status="SKIP",
            note="" if other_col else "no decorative colour layers",
        )
        # The beauty read of every colour layer, kept as its own reported mark: a difference
        # between it and the gated albedo value IS the lighting, and under the owner's rule
        # lighting is not a defect.
        video_col = [
            entry(
                "PASS" if (r.get("video_value") or 0.0) <= (r.get("threshold") or 0.0) else "LOW",
                r.get("video_value"),
                r.get("threshold"),
                "<=",
                layer=r.get("layer"),
                pass_index=r.get("pass_index"),
                archetype=r.get("archetype"),
                albedo_value=r.get("value"),
                colour_channel=r.get("colour_channel"),
            )
            for r in col_layers
            if r.get("video_value") is not None
        ]
        appearance["colour_video"] = aggregate(
            video_col, "<=", empty_status="SKIP", note="" if video_col else "no beauty-pixel read"
        )
        hard["identity"] = aggregate(
            identity_layers(u, gated, kept), ">=", empty_status="SKIP", note=""
        )
    if v2:
        # SPEC §4.1: the two new gates, over model: (v3: and proc:) bindings only.
        emb = glue.embodiment_layers(u, gated, vis_pred, v3)
        hard["embodiment"] = aggregate(
            emb, ">=", empty_status="SKIP", note="" if emb else "no model:/proc: bindings"
        )
        prov = glue.provenance_layers(u, gated, GATE_VERSION_V2)
        hard["asset_provenance"] = aggregate(
            prov, ">=", empty_status="SKIP", note="" if prov else "no model: bindings"
        )

    # ---------------------------------------------------------------- stability
    if decoded == 0:
        hard["stability"] = entry("FAIL", None, STAB_P95_MAX, "<=", note="no frames decoded")
    elif not pair_values and fine_values:
        pv = np.array(fine_values)
        value = float(np.percentile(pv, 95))
        hard["stability"] = entry(
            "PASS" if value <= STAB_P95_MAX else "FAIL",
            _round(value, 5),
            STAB_P95_MAX,
            "<=",
            pairs=len(fine_values),
            max_pair=_round(float(pv.max()), 5),
            worst_pair_end_frame=None,
            mean_background_block_frac=_round(float(np.mean(fine_bg_frac)), 3),
            mode="fine_4px_fallback",
            unit="p95 over frame pairs of p95 |Δ luma| over static 4px cells (no static 16px "
            "block survived the moving-object exclusion)",
        )
    elif not pair_values:
        hard["stability"] = entry(
            "SKIP",
            None,
            STAB_P95_MAX,
            "<=",
            note="no valid frame pairs with static background: moving objects cover the frame "
            "or every pair has a black/white frame (that is technical's to fail)",
        )
    else:
        pv = np.array(pair_values)
        value = float(np.percentile(pv, 95))
        hard["stability"] = entry(
            "PASS" if value <= STAB_P95_MAX else "FAIL",
            _round(value, 5),
            STAB_P95_MAX,
            "<=",
            pairs=len(pair_values),
            max_pair=_round(float(pv.max()), 5),
            worst_pair_end_frame=int(np.argmax(pv)) + 1,
            mean_background_block_frac=_round(float(np.mean(pair_bg_frac)), 3),
            mode="block_16px",
            unit="p95 over frame pairs of p95 |Δ luma| over static 16px background blocks",
        )

    # ---------------------------------------------------------------- soft metrics
    soft = soft_metrics(u, kept, notes)
    gates_here = HARD_GATES_V3 if v3 else (HARD_GATES_V2 if v2 else HARD_GATES)
    unexpected: list[str] = []
    if v3:
        # GATE-ADAPTATION §5.1: ``hard`` holds the ANSWER gate and is the only thing the verdict
        # is computed from; ``appearance`` holds the report, which ranks (select_best) but never
        # rejects. The two dicts are disjoint and together cover every mark v2 carried.
        appearance = {k: (appearance[k] if k in appearance else hard[k]) for k in APPEARANCE_MARKS}
        hard = {k: hard[k] for k in gates_here}
        unexpected = glue.annotate({**hard, **appearance}, gated, vis_pred, albedo_ok)
    elif v2:
        hard = {k: hard[k] for k in gates_here}
        unexpected = glue.annotate(hard, gated, vis_pred, albedo_ok)
    failed = [k for k in gates_here if hard[k]["status"] == "FAIL"]
    appearance_failed = [k for k in appearance if appearance[k]["status"] == "FAIL"]
    record = {
        "schema": SCHEMA if v3 else (SCHEMA_V2 if v2 else V1_SCHEMA),
        "gate_version": GATE_VERSION if v3 else (GATE_VERSION_V2 if v2 else V1_GATE_VERSION),
        "family": u.plan.get("family"),
        "sample": u.plan.get("sample"),
        "domain_index": u.plan.get("domain_index"),
        "domain_key": u.plan.get("domain_key"),
        "render_dir": str(u.render_dir),
        "video": str(video),
        "plan": str(u.plan_path),
        "plan_sha256": plan_sha,
        "state": str(u.state_path),
        "native": native,
        "view": view,
        "ray_compensated": ray_compensated,
        "verdict": "FAIL" if failed else "PASS",
        "failed": failed,
        "gated_layers": [
            {
                "layer": g.id,
                "element": g.binding.get("element"),
                "pass_index": g.binding.get("pass_index"),
                "archetype": g.archetype,
                "colour_rule": g.colour_rule,
                "answer_bearing": g.answer_bearing,
                "answer_bearing_source": g.source,
            }
            for g in gated
        ],
        "gated_rule": gated_rule,
        "excluded_layers": excluded,
        "unbound": len(u.plan.get("unbound", []) or []),
        "sampled_frames": sorted(kept),
        "hard": hard,
        "soft": soft,
        "notes": notes,
        "gate_seconds": round(time.time() - t0, 2),
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    if v3:
        record["appearance"] = appearance
        record["appearance_failed"] = appearance_failed
        record["report_only"] = bool(report_only)
        # What the verdict WOULD be if the appearance marks still vetoed. Recorded so the first
        # full pass can be audited -- and so nobody has to take the split on trust.
        record["verdict_strict"] = "FAIL" if (failed or appearance_failed) else "PASS"
        # GATE-ADAPTATION §3.4 + §5 "the rest": a stability bar is meaningless across sample
        # counts and denoisers, so the record carries the ones it was measured at, and whether
        # the colour value came off a real albedo AOV at all.
        cycles = (render_meta or {}).get("cycles") or {}
        record["render_settings"] = {
            k: cycles.get(k) for k in ("samples", "denoise", "denoiser", "denoise_prefilter")
        }
        record["render_settings"]["view_transform"] = (
            (render_meta or {}).get("realism") or {}
        ).get("view_transform") or (u.plan.get("render") or {}).get("view_transform")
        record["render_settings"]["diffcol"] = bool((render_meta or {}).get("diffcol"))
    if v2:
        for item, g in zip(record["gated_layers"], gated):
            item.update(glue.layer_summary(g))
        record["unexpected_pass"] = unexpected
        record["real_v2"] = glue.real_v2_block(u, vis_pred)
    record["summary"] = summarise(record)
    return record


def soft_metrics(u: UnitInputs, kept: dict[int, np.ndarray], notes: list[str]) -> dict[str, Any]:
    """Rank-only quality metrics.

    Args:
        u: Unit inputs.
        kept: Sampled valid frames.
        notes: List to append provenance notes to.

    Returns:
        ``flatness``, ``ground_texture_energy``, ``saturation_p90``, ``dressing_count``,
        ``render_seconds``.
    """
    frames = sorted(kept)
    picks = [frames[i] for i in evenly_spaced(len(frames), 3)] if frames else []
    flat, energy, sat = [], [], []
    for f in picks:
        frame = kept[f]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
        lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
        hb, wb = lap.shape[0] // FLAT_BLOCK, lap.shape[1] // FLAT_BLOCK
        var = (
            lap[: hb * FLAT_BLOCK, : wb * FLAT_BLOCK]
            .reshape(hb, FLAT_BLOCK, wb, FLAT_BLOCK)
            .var(axis=(1, 3))
        )
        flat.append(float((var < FLAT_EPS).mean()))
        bg = np.ones((hb, wb), dtype=bool)
        if u.idpass is not None and f < u.idpass.frames:
            objs = cv2.dilate(u.idpass.union(f).astype(np.uint8), np.ones((3, 3), np.uint8))
            per = FLAT_BLOCK // QUARTER
            grid = np.zeros((hb * per, wb * per), dtype=bool)
            mh, mw = min(hb * per, objs.shape[0]), min(wb * per, objs.shape[1])
            grid[:mh, :mw] = objs[:mh, :mw].astype(bool)
            bg = ~grid.reshape(hb, per, wb, per).any(axis=(1, 3))
        if bg.any():
            energy.append(float(np.median(np.sqrt(var[bg]))))
        _, s, _ = rgb_to_hsv(frame[::2, ::2, ::-1])
        sat.append(float(np.percentile(s, 90)))
    render = u.render or {}
    dressing = None
    d = render.get("dressing")
    if isinstance(d, dict):
        dressing = _find_number(d, ("count", "placed", "n"))
    if dressing is None:
        dressing = _find_number(render, ("dressing_count",))
    if dressing is None:
        dressing = _find_number(render.get("stats"), ("dressing_count",))
    if dressing is None:
        pd = u.plan.get("dressing") or {}
        if pd:
            dressing = float(pd.get("count", 0)) if pd.get("enabled", True) else 0.0
            notes.append("dressing_count taken from the plan (render.json does not record it)")
    seconds = _find_number(render, ("render_seconds",))
    timings = render.get("timings")
    if seconds is None and isinstance(timings, dict):
        seconds = _find_number(timings, ("total_s", "total", "render_s", "wall_s", "seconds"))
        if seconds is None:
            nums = [
                v
                for v in timings.values()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            ]
            seconds = float(sum(nums)) if nums else None
    return {
        "flatness": _round(float(np.mean(flat))) if flat else None,
        "ground_texture_energy": _round(float(np.mean(energy)), 3) if energy else None,
        "saturation_p90": _round(float(np.mean(sat))) if sat else None,
        "dressing_count": int(dressing) if dressing is not None else None,
        "render_seconds": _round(seconds, 2) if seconds is not None else None,
        "frames_measured": picks,
        "flatness_rule": {"block_px": FLAT_BLOCK, "laplacian_var_below": FLAT_EPS},
    }


def summarise(record: dict[str, Any]) -> str:
    """One-line gate summary for contact-sheet captions.

    v3 records read every mark out of ``hard`` UNION ``appearance``, so the caption still shows
    silhouette / visibility / stability -- with a ``?`` instead of a ``!``, because an
    appearance mark reports, it does not veto.
    """
    h = {**record["hard"], **(record.get("appearance") or {})}
    reported = set(record.get("appearance") or {})

    def mark(name: str) -> str:
        if h[name]["status"] != "FAIL":
            return ""
        return "?" if name in reported else "!"

    def num(x: Any, fmt: str) -> str:
        return "-" if x is None else format(x, fmt)

    place = h["placement"]
    col = h["colour"]
    col_txt = "skip" if col["status"] == "SKIP" else num(col["value"], ".1f")
    parts = [
        record["verdict"] if not record["failed"] else "FAIL[" + ",".join(record["failed"]) + "]",
        *(
            ["report[" + ",".join(record["appearance_failed"]) + "]"]
            if record.get("appearance_failed")
            else []
        ),
        f"fmt{mark('format')}",
        f"tech{mark('technical')}",
        f"place{mark('placement')} {num(place['value'], '.1f')}/{num(place['threshold'], '.0f')}px",
        f"pres{mark('presence')} {num(h['presence']['value'], '.2f')}",
        f"sil{mark('silhouette')} {num(h['silhouette']['value'], '.2f')}",
        f"col{mark('colour')} {col_txt}",
        f"vis{mark('visibility')} {num(h['visibility']['value'], '.2f')}",
        f"stab{mark('stability')} {num(h['stability']['value'], '.3f')}",
    ]
    if "identity" in h:
        ident = h["identity"]
        parts.insert(6, f"id{mark('identity')} " + ("skip" if ident["status"] == "SKIP" else "ok"))
    if "embodiment" in h:
        emb = h["embodiment"]
        emb_txt = "skip" if emb["status"] == "SKIP" else num(emb["value"], ".2f")
        parts.insert(6, f"emb{mark('embodiment')} {emb_txt}")
    if "asset_provenance" in h:
        prov = h["asset_provenance"]
        prov_txt = "skip" if prov["status"] == "SKIP" else str(prov["status"]).lower()
        parts.append(f"prov{mark('asset_provenance')} {prov_txt}")
    if record.get("unexpected_pass"):
        parts.append("unexpected[" + ",".join(record["unexpected_pass"]) + "]")
    return "  ".join(parts)


def unit_paths(root: Path, unit: str) -> tuple[Path, Path, Path]:
    """Render dir, plan and gate paths for ``F/S/d`` under an output root."""
    fam, sample, dom = unit.strip("/").split("/")
    return (
        root / "renders" / fam / sample / dom,
        root / "plans" / fam / sample / f"{dom}.json",
        root / "gates" / fam / sample / f"{dom}.json",
    )


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2))
    tmp.replace(path)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Arguments (defaults to ``sys.argv``).

    Returns:
        Process exit code: 0 when a gate file was written (whatever its verdict, including
        ``not_rendered``), 2 on a missing plan (with no ``blocked.json``) or state.
    """
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--root", type=Path, help="output root (outputs/bench500-blender)")
    ap.add_argument("--unit", action="append", default=[], help="F/S/d under --root (repeatable)")
    ap.add_argument("--render", type=Path)
    ap.add_argument("--plan", type=Path)
    ap.add_argument("--state", type=Path)
    ap.add_argument("--card", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--sample-frames", type=int, default=SAMPLE_FRAMES)
    ap.add_argument(
        "--v3",
        action="store_true",
        help="Gate with the v3 split: an ANSWER gate that vetoes (format, technical, placement, "
        "presence, embodiment, identity, answer-colour off the albedo AOV, asset_provenance) "
        "and an APPEARANCE report that measures and ranks but never rejects (visibility, "
        "silhouette, decorative colour, the beauty-pixel colour read, stability). Requires a "
        "bench500-plan/v2 plan.",
    )
    ap.add_argument(
        "--report-only",
        dest="report_only",
        action="store_true",
        default=True,
        help="v3: record report_only and verdict_strict so the first full pass discards nothing "
        "before a human has looked at it (default on).",
    )
    ap.add_argument("--no-report-only", dest="report_only", action="store_false")
    ap.add_argument("--print", action="store_true", help="print the summary line")
    ap.add_argument(
        "--predict",
        action="store_true",
        help="write the expected values (state + plan + descriptors + render.json geometry, "
        "no video) instead of gating; v2 plans only",
    )
    ap.add_argument(
        "--objects",
        type=Path,
        default=None,
        help="object descriptor directory (default configs/bench500/objects)",
    )
    ap.add_argument(
        "--assets-root",
        type=Path,
        default=None,
        help="root the descriptors' build.blend paths resolve under (asset_provenance)",
    )
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    jobs: list[tuple[Path, Path, Path]] = []
    if args.unit:
        if args.root is None:
            ap.error("--unit needs --root")
        jobs = [unit_paths(args.root, unit) for unit in args.unit]
    elif args.render and args.plan:
        out = args.out
        if out is None:
            if not args.plan.exists():
                ap.error(f"plan missing: {args.plan} (give --out)")
            plan = json.loads(args.plan.read_text())
            base = args.root or args.render.parents[3]
            out = (
                base
                / "gates"
                / str(plan["family"])
                / str(plan["sample"])
                / f"{plan['domain_index']}.json"
            )
        jobs = [(args.render, args.plan, out)]
    else:
        ap.error("give --root with --unit, or --render and --plan")
    code = 0
    for render_dir, plan_path, out in jobs:
        info = not_rendered_reason(plan_path, render_dir, args.card)
        if info is not None:
            record = not_rendered_record(plan_path, render_dir, info)
            write_json(out, record)
            logger.info("%s -> %s  %s", render_dir, out, record["summary"])
            if args.print:
                print(record["summary"])
            continue
        try:
            unit = load_unit(
                render_dir,
                plan_path,
                args.state,
                args.card,
                args.root,
                args.objects,
                args.assets_root,
            )
        except GateInputError as exc:
            logger.error("%s: %s", render_dir, exc)
            code = 2
            continue
        try:
            if args.predict:
                import gate_real_unit as glue

                if args.out is None:
                    out = out.with_name(out.stem + ".predict.json")
                record = glue.predict_unit(unit)
            else:
                record = gate_unit(
                    unit,
                    sample_frames=args.sample_frames,
                    v3=args.v3,
                    report_only=args.report_only,
                )
        except GateInputError as exc:
            logger.error("%s: %s", render_dir, exc)
            code = 2
            continue
        finally:
            unit.masks.close()
        write_json(out, record)
        logger.info("%s -> %s  %s", render_dir, out, record["summary"])
        if args.print:
            print(record["summary"])
    return code


if __name__ == "__main__":
    sys.exit(main())
