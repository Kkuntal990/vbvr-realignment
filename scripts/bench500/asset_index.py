#!/usr/bin/env python3
"""Index the Blender asset root: measured HDRIs and measured PBR sets for the plan compiler.

Every property the plan compiler selects on is MEASURED from the files, not read from a name,
because a name lies: ``Fabric054`` reads as neutral linen and is an 83%-red tartan, and
``Tiles101`` reads as a pale tile and is a blue delft motif. Names only contribute tags (what
the thing IS: wood, stone, indoor, overcast); colour, value, pattern and light are measured.

HDRIs (``<root>/hdri/*.hdr|*.exr``), solid-angle weighted over the equirectangular sphere:
mean / upper-hemisphere / lower-hemisphere luminance, mean linear colour, correlated colour
temperature (McCamy), the key light (energy share and direction of the brightest 1% of the
sphere, in Blender world axes), horizontal irradiance and ``strength_suggested`` fitted to the
realism stack's render-calibrated strengths.

PBR sets (``<root>/pbr/<Set>/``): albedo mean colour (linear mean re-encoded to sRGB, so it is
the colour the render reflects), its hue / saturation / value, per-pixel saturation and value
and chroma spread, dark and red fractions and the hazard verdicts of
``scripts/themes/audit_material_hazards.py`` (dark, patterned, decorative, red), roughness mean,
available maps, a life-size tile width in world units, and provenance (``source``, ``licence``,
``url``) read from the set's ``SOURCE.json`` sidecar (``source: theme-real-v3`` with no licence or
url when a set has none).

``<root>/textures`` holds image-model-generated photographs. This route forbids generative image
models, so they are listed as excluded and never selectable.

Output is deterministic (sorted, rounded, no timestamps) so plans can pin its sha256.

Example:
    .venv/bin/python scripts/bench500/asset_index.py \
        --assets-root outputs/bench500-blender/assets-local/theme-real-v3 \
        --out configs/bench500/asset_index.json
"""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import logging
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "themes"))

import audit_material_hazards as hazards  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from asset_tags import (  # noqa: E402
    DEFAULT_TILE_WORLD,
    TILE_WORLD_BY_TAG,
    lighting_tags_for_words,
    material_tags_for_words,
    name_tokens,
)

logger = logging.getLogger(__name__)

SCHEMA = "bench500-asset-index/v1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "configs" / "bench500" / "asset_index.json"

HDRI_SUFFIXES = (".hdr", ".exr")
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".exr", ".tif", ".tiff")
MIN_FILE_BYTES = 1024
SOURCE_SIDECAR = "SOURCE.json"
UNKNOWN_SOURCE = "theme-real-v3"

# Equirectangular maps are measured at this size: 512 x 256 keeps a 0.5 deg sun disc as a few
# pixels of energy (INTER_AREA preserves integrated radiance) and reads a 2K map in ~50 ms.
HDRI_MEASURE_WIDTH = 512
# The key light is the brightest KEY_SOLID_ANGLE_FRACTION of the sphere. The sun subtends
# ~6e-6 of the sphere, a window or softbox ~1e-3, so 1% captures either without swallowing
# the sky.
KEY_SOLID_ANGLE_FRACTION = 0.01
# Environment strength = STRENGTH_SCALE * E ** STRENGTH_EXPONENT, E the horizontal irradiance
# (cosine-weighted upper hemisphere, see measure_hdri). MEASURED 2026-09-14: least-squares fit in
# log space to the 8 render-calibrated strengths in HDRI_STRENGTH_FOR_VARIANT whose scenes are
# front-lit (hedge_maze, corn_maze, hay_bale_maze, container_yard, solar_farm, seed_tray,
# pool_surface, ink_rollers). Log RMS error 0.18, against 0.23 for the same fit on the plain
# sphere mean -- a top-down ground is exposed by what falls on it, not by the whole sphere. The
# exponent is compressive, so a night map is lifted into a legible range without becoming day.
# Scene-specific corrections (library_stacks 3.10 under tall shelving, the backlit O-17 rigs at
# 0.26-0.62) are occlusion and rig effects no environment measurement can predict; excluded.
STRENGTH_SCALE = 0.578
STRENGTH_EXPONENT = -0.456
STRENGTH_RANGE = (0.25, 3.5)

WARM_CCT_K = 4300.0
COOL_CCT_K = 6800.0
DIM_LUMINANCE = 0.12
BRIGHT_LUMINANCE = 1.0
HARD_KEY_FRACTION = 0.35
SOFT_KEY_FRACTION = 0.12

PBR_MEASURE_SIZE = 256
# Mean CIELAB a*b* distance of each pixel from the map's mean chroma. A MOTIF map (Tiles101's
# delft print 21.4, Fabric054's tartan 13.8, Ground037's grass-in-dirt 10.1, Bricks031 8.7) keeps
# its own hue pattern under a multiplicative tint, so it cannot carry a target hue; uniformly
# coloured maps (every wood 1.1-3.1, Metal032 0.5, Paper001 0.2) can, whatever their mean hue.
MOTIF_CHROMA_SPREAD = 8.0
# Texture statistics at the size a map is actually seen: a 10-unit play area across ~1024 render
# pixels, the map repeated once per tile_world. ``*_fine`` is the std (0-255) of what a
# sigma = 2 px Gaussian removes (periods of a few render pixels: aliasing and noise), and
# ``*_anisotropy`` the structure-tensor coherence (0 isotropic, 1 parallel stripes).
RENDER_PX_WORLD = 10.0 / 1024.0
FINE_SIGMA_PX = 2.0
# Ground verdicts, measured on the 34 theme-real-v3 sets: CorrugatedSteel005's corrugation lives in
# its NORMAL map (relief fine 21.0, anisotropy 1.00; colour 4.4 / 0.07) and read as aliased
# vertical stripes on G-13; Planks012 relief 14.5 / 0.95. Snow011 albedo fine 20.8 and the tile
# prints (30.7, 34.2) read as noise. Plastic010 (value spread 0.5, relief 0.18) and Metal032
# (3.7, 0.06) render as dead-flat grey.
STRIPE_ANISOTROPY = 0.8
STRIPE_FINE = 10.0
NOISE_FINE = 18.0
FLAT_VALUE_SPREAD = 4.0
FLAT_RELIEF_FINE = 1.0
MIRROR_ROUGHNESS = 0.35


@dataclass
class HdriEntry:
    """Measured environment map.

    Attributes:
        name: File name under the hdri root.
        stem: Name without resolution suffix and extension.
        bytes: File size.
        sha256: File content hash.
        width: Native width in pixels.
        height: Native height in pixels.
        mean_luminance: Solid-angle weighted mean linear luminance of the sphere.
        horizontal_irradiance: Cosine-weighted upper-hemisphere luminance per steradian, i.e.
            what exposes a horizontal ground (irradiance / 2 pi).
        upper_luminance: Same over the upper hemisphere (sky / ceiling).
        lower_luminance: Same over the lower hemisphere (ground / floor).
        mean_rgb_linear: Solid-angle weighted mean linear RGB.
        cct_k: Correlated colour temperature of the mean colour (McCamy).
        key_fraction: Share of total energy in the brightest 1% of the sphere.
        key_direction: Unit vector toward the key light in Blender world axes (z up).
        key_elevation_deg: Key-light elevation above the horizon.
        key_azimuth_deg: Key-light azimuth, atan2(y, x) in Blender world axes.
        strength_suggested: Background strength that normalises exposure.
        tags: Name-derived plus measured tags.
    """

    name: str
    stem: str
    bytes: int
    sha256: str
    width: int
    height: int
    mean_luminance: float
    horizontal_irradiance: float
    upper_luminance: float
    lower_luminance: float
    mean_rgb_linear: list[float]
    cct_k: float
    key_fraction: float
    key_direction: list[float]
    key_elevation_deg: float
    key_azimuth_deg: float
    strength_suggested: float
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return asdict(self)


@dataclass
class PbrEntry:
    """Measured scanned material set.

    Attributes:
        name: Folder name under the pbr root.
        maps: Map kind -> file name.
        albedo_rgb: Mean albedo as sRGB 0-255 (linear mean, re-encoded).
        albedo_linear: Mean albedo, linear 0-1.
        albedo_linear_p99: Per-channel 99th percentile of the linear albedo (how far a tint
            can brighten the map before its brightest texels exceed a physical reflectance).
        hue_deg: Hue of albedo_rgb in degrees.
        saturation: HSV saturation of albedo_rgb, 0-1.
        value: HSV value of albedo_rgb, 0-1.
        sat_p90: 90th percentile per-pixel saturation, 0-1.
        mean_saturation: Mean per-pixel saturation, 0-255 (hazard-audit units).
        mean_value: Mean per-pixel value, 0-255 (hazard-audit units).
        value_spread: Per-pixel value standard deviation, 0-255.
        chroma_spread: Mean CIELAB a*b* distance from the mean chroma (motif detector).
        dark_fraction: Fraction of pixels with value below the audit's dark gate.
        red_fraction: Fraction of pixels inside the evaluators' red gate.
        roughness_mean: Mean of the roughness map, 0-1, or None if absent.
        tile_world: Life-size tile width in world units.
        hazards: Verdicts of the material hazard audit (red, dark, patterned, decorative).
        tint_hazards: What stops a multiplicative tint carrying a hue (dark, patterned, motif).
        tintable: True when tint_hazards is empty.
        tags: Name-derived plus measured tags.
        fine_contrast: Colour-map luminance std at periods of a few render pixels, 0-255.
        anisotropy: Colour-map structure-tensor coherence at render scale, 0-1.
        relief_fine: Normal-map (x, y) std at periods of a few render pixels, 0-255.
        relief_anisotropy: Normal-map structure-tensor coherence at render scale, 0-1.
        ground_hazards: Why the set makes a bad ground at render scale (stripes, fine_noise,
            flat).
        source: Where the set came from (``ambientCG``, ``Poly Haven``), from ``SOURCE.json``;
            ``theme-real-v3`` when the set carries no sidecar.
        licence: Licence of the files (``CC0 1.0``), or None when unrecorded.
        url: The asset's page at its source, or None when unrecorded.
    """

    name: str
    maps: dict[str, str]
    albedo_rgb: list[int]
    albedo_linear: list[float]
    albedo_linear_p99: list[float]
    hue_deg: float
    saturation: float
    value: float
    sat_p90: float
    mean_saturation: float
    mean_value: float
    value_spread: float
    chroma_spread: float
    dark_fraction: float
    red_fraction: float
    roughness_mean: float | None
    tile_world: float
    hazards: list[str] = field(default_factory=list)
    tint_hazards: list[str] = field(default_factory=list)
    tintable: bool = True
    tags: list[str] = field(default_factory=list)
    fine_contrast: float = 0.0
    anisotropy: float = 0.0
    relief_fine: float = 0.0
    relief_anisotropy: float = 0.0
    ground_hazards: list[str] = field(default_factory=list)
    source: str = UNKNOWN_SOURCE
    licence: str | None = None
    url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return asdict(self)


def read_provenance(folder: Path) -> tuple[str, str | None, str | None]:
    """Source, licence and url of a PBR set from its ``SOURCE.json`` sidecar.

    Args:
        folder: Set directory.

    Returns:
        ``(source, licence, url)``; ``(UNKNOWN_SOURCE, None, None)`` without a readable sidecar.
    """
    sidecar = folder / SOURCE_SIDECAR
    if not sidecar.is_file():
        return UNKNOWN_SOURCE, None, None
    try:
        data = json.loads(sidecar.read_text())
    except (OSError, ValueError) as error:
        logger.warning("unreadable %s: %s", sidecar, error)
        return UNKNOWN_SOURCE, None, None
    if not isinstance(data, dict):
        return UNKNOWN_SOURCE, None, None
    source = str(data.get("source") or UNKNOWN_SOURCE)
    licence = data.get("licence")
    url = data.get("url")
    return source, (str(licence) if licence else None), (str(url) if url else None)


def render_scale_texture(channels: list[np.ndarray], tile_world: float) -> tuple[float, float]:
    """Fine-detail energy and anisotropy of map channels as seen at render scale.

    Args:
        channels: 2-D float channels of one map (luminance, or a normal map's x and y).
        tile_world: World width of one repeat.

    Returns:
        ``(fine, anisotropy)``: RMS over channels of the std removed by a sigma = FINE_SIGMA_PX
        blur, and the structure-tensor coherence of the summed gradient moments.
    """
    n = max(8, int(round(tile_world / RENDER_PX_WORLD)))
    moments = np.zeros(3)
    fines = []
    for channel in channels:
        img = cv2.resize(channel.astype(np.float64), (n, n), interpolation=cv2.INTER_AREA)
        img = np.tile(img, (2, 2))  # the map repeats: blur across its seam, measure one tile
        residual = img - cv2.GaussianBlur(img, (0, 0), FINE_SIGMA_PX)
        fines.append(float(residual[n // 2 : n // 2 + n, n // 2 : n // 2 + n].std()))
        smooth = cv2.GaussianBlur(img, (0, 0), 1.0)
        gx = cv2.Sobel(smooth, cv2.CV_64F, 1, 0, ksize=3)
        gy = cv2.Sobel(smooth, cv2.CV_64F, 0, 1, ksize=3)
        moments += [(gx * gx).mean(), (gy * gy).mean(), (gx * gy).mean()]
    jxx, jyy, jxy = moments
    coherence = math.sqrt((jxx - jyy) ** 2 + 4.0 * jxy**2) / (jxx + jyy + 1e-9)
    return float(np.sqrt(np.mean(np.square(fines)))), float(coherence)


def ground_verdicts(
    value_spread: float,
    fine: float,
    aniso: float,
    relief: float,
    relief_aniso: float,
    *,
    metal: bool = False,
    roughness: float | None = None,
) -> list[str]:
    """Render-scale reasons a PBR set makes a bad ground (STRIPE_*, NOISE_FINE, FLAT_*, MIRROR_*).

    ``mirror``: a metal scan (rendered fully metallic) smoother than MIRROR_ROUGHNESS reflects
    the HDRI's zenith straight into a top-down camera -- Metal007 (roughness 0.16) blew out
    G-13 d3's whole play area.
    """
    out = []
    if metal and roughness is not None and roughness < MIRROR_ROUGHNESS:
        out.append("mirror")
    if (aniso >= STRIPE_ANISOTROPY and fine >= STRIPE_FINE) or (
        relief_aniso >= STRIPE_ANISOTROPY and relief >= STRIPE_FINE
    ):
        out.append("stripes")
    if fine >= NOISE_FINE:
        out.append("fine_noise")
    if value_spread < FLAT_VALUE_SPREAD and relief < FLAT_RELIEF_FINE and not metal:
        out.append("flat")  # a rough metal still carries the environment's reflection
    return out


def srgb_to_linear(values: np.ndarray) -> np.ndarray:
    """Decode sRGB 0-1 to linear 0-1."""
    values = np.asarray(values, dtype=np.float64)
    return np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(values: np.ndarray) -> np.ndarray:
    """Encode linear 0-1 to sRGB 0-1."""
    values = np.clip(np.asarray(values, dtype=np.float64), 0.0, 1.0)
    return np.where(values <= 0.0031308, values * 12.92, 1.055 * values ** (1 / 2.4) - 0.055)


def mccamy_cct(rgb_linear: np.ndarray) -> float:
    """Correlated colour temperature of a linear Rec.709 colour (McCamy's approximation).

    Args:
        rgb_linear: Linear RGB triple.

    Returns:
        Temperature in kelvin, clamped to [1500, 25000].
    """
    r, g, b = (float(v) for v in rgb_linear)
    x_ = 0.4124 * r + 0.3576 * g + 0.1805 * b
    y_ = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z_ = 0.0193 * r + 0.1192 * g + 0.9505 * b
    total = x_ + y_ + z_
    if total <= 1e-9:
        return 6500.0
    x, y = x_ / total, y_ / total
    if abs(0.1858 - y) < 1e-9:
        return 25000.0
    n = (x - 0.3320) / (0.1858 - y)
    cct = 449.0 * n**3 + 3525.0 * n**2 + 6823.3 * n + 5520.33
    return float(min(max(cct, 1500.0), 25000.0))


def file_sha256(path: Path) -> str:
    """Hash a file's bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def usable_file(path: Path) -> bool:
    """True for a real file: not a dotfile / AppleDouble stub, not a truncated download."""
    return (
        path.is_file() and not path.name.startswith(".") and path.stat().st_size >= MIN_FILE_BYTES
    )


def hdri_stem(name: str) -> str:
    """Strip the extension and a trailing resolution token (``_2k``)."""
    stem = Path(name).stem
    return re.sub(r"_\d+k$", "", stem, flags=re.IGNORECASE)


def measure_hdri(path: Path) -> HdriEntry:
    """Measure one equirectangular environment map.

    Args:
        path: .hdr or .exr file.

    Returns:
        The measured entry (strength and tags included).

    Raises:
        ValueError: If the image cannot be decoded.
    """
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None or raw.ndim != 3 or raw.shape[2] < 3:
        raise ValueError(f"cannot decode environment map {path}")
    height, width = raw.shape[:2]
    rgb = np.ascontiguousarray(raw[:, :, 2::-1]).astype(np.float32)
    small_w = min(HDRI_MEASURE_WIDTH, width)
    small_h = max(2, small_w // 2)
    rgb = cv2.resize(rgb, (small_w, small_h), interpolation=cv2.INTER_AREA).astype(np.float64)
    rgb = np.nan_to_num(np.maximum(rgb, 0.0))
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]

    theta = (np.arange(small_h) + 0.5) / small_h * np.pi  # 0 at the zenith
    row_weight = np.sin(theta)
    weight = np.broadcast_to(row_weight[:, None], lum.shape)
    total_weight = float(weight.sum())
    mean_lum = float((lum * weight).sum() / total_weight)
    half = small_h // 2
    upper = float((lum[:half] * weight[:half]).sum() / weight[:half].sum())
    lower = float((lum[half:] * weight[half:]).sum() / weight[half:].sum())
    mean_rgb = (rgb * weight[..., None]).sum(axis=(0, 1)) / total_weight
    cosine = np.maximum(np.cos(theta), 0.0)
    horizontal = float(
        (lum[:half] * (row_weight * cosine)[:half, None]).sum() / weight[:half].sum()
    )

    energy = (lum * weight).ravel()
    order = np.argsort(-lum.ravel(), kind="stable")
    cumulative_weight = np.cumsum(weight.ravel()[order])
    key_count = int(np.searchsorted(cumulative_weight, KEY_SOLID_ANGLE_FRACTION * total_weight))
    key_count = max(1, key_count)
    key_idx = order[:key_count]
    total_energy = float(energy.sum())
    key_fraction = float(energy[key_idx].sum() / total_energy) if total_energy > 0 else 0.0

    rows, cols = np.divmod(key_idx, small_w)
    elevation = np.pi / 2 - (rows + 0.5) / small_h * np.pi
    u = (cols + 0.5) / small_w
    # Blender equirectangular: u = (pi - atan2(y, x)) / (2 pi), v measured from the bottom.
    azimuth = np.pi - 2 * np.pi * u
    vectors = np.stack(
        [
            np.cos(elevation) * np.cos(azimuth),
            np.cos(elevation) * np.sin(azimuth),
            np.sin(elevation),
        ],
        axis=1,
    )
    direction = (vectors * energy[key_idx][:, None]).sum(axis=0)
    norm = float(np.linalg.norm(direction))
    direction = direction / norm if norm > 0 else np.array([0.0, 0.0, 1.0])
    key_elevation = math.degrees(math.asin(max(-1.0, min(1.0, float(direction[2])))))
    key_azimuth = math.degrees(math.atan2(float(direction[1]), float(direction[0])))

    strength = STRENGTH_SCALE * max(horizontal, 1e-6) ** STRENGTH_EXPONENT
    strength = min(max(strength, STRENGTH_RANGE[0]), STRENGTH_RANGE[1])
    cct = mccamy_cct(mean_rgb)

    stem = hdri_stem(path.name)
    tags = lighting_tags_for_words(name_tokens(stem))
    for token in name_tokens(stem):
        if token not in tags:
            tags.append(token)
    measured = []
    measured.append("warm" if cct < WARM_CCT_K else "cool" if cct > COOL_CCT_K else "neutral")
    if mean_lum < DIM_LUMINANCE:
        measured.append("dim")
    elif mean_lum > BRIGHT_LUMINANCE:
        measured.append("bright")
    if key_fraction >= HARD_KEY_FRACTION:
        measured.append("hard_light")
    elif key_fraction < SOFT_KEY_FRACTION:
        measured.append("soft_light")
    if "outdoor" in tags and "night" not in tags and mean_lum >= DIM_LUMINANCE:
        measured.append("day")
        if key_fraction >= HARD_KEY_FRACTION and "overcast" not in tags:
            measured.append("sunny")
    for tag in measured:
        if tag not in tags:
            tags.append(tag)

    return HdriEntry(
        name=path.name,
        stem=stem,
        bytes=path.stat().st_size,
        sha256=file_sha256(path),
        width=int(width),
        height=int(height),
        mean_luminance=round(mean_lum, 5),
        horizontal_irradiance=round(horizontal, 5),
        upper_luminance=round(upper, 5),
        lower_luminance=round(lower, 5),
        mean_rgb_linear=[round(float(v), 5) for v in mean_rgb],
        cct_k=round(cct, 1),
        key_fraction=round(key_fraction, 4),
        key_direction=[round(float(v), 4) for v in direction],
        key_elevation_deg=round(key_elevation, 2),
        key_azimuth_deg=round(key_azimuth, 2),
        strength_suggested=round(strength, 3),
        tags=sorted(tags),
    )


def find_map(folder: Path, token: str) -> Path | None:
    """First usable image in a PBR folder whose name contains ``token`` (case-insensitive)."""
    for candidate in sorted(folder.iterdir()):
        if not usable_file(candidate) or candidate.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        if token in candidate.name.lower():
            return candidate
    return None


def pbr_base_words(name: str) -> list[str]:
    """Words of a set name without its catalogue number (``PavingStones037`` -> paving, stones)."""
    base = re.sub(r"\d+[A-Za-z]?$", "", name)
    return name_tokens(base)


def measure_pbr(folder: Path) -> PbrEntry:
    """Measure one scanned PBR set.

    Args:
        folder: Set directory holding at least a ``*_Color`` map.

    Returns:
        The measured entry.

    Raises:
        ValueError: If the colour map is missing or unreadable.
    """
    maps: dict[str, Path] = {}
    for kind, token in (
        ("color", "_color"),
        ("roughness", "_roughness"),
        ("normal", "_normalgl"),
        ("ao", "_ambientocclusion"),
        ("displacement", "_displacement"),
    ):
        found = find_map(folder, token)
        if found is not None:
            maps[kind] = found
    if "color" not in maps:
        raise ValueError(f"no colour map in {folder}")
    raw = cv2.imread(str(maps["color"]), cv2.IMREAD_COLOR)
    if raw is None:
        raise ValueError(f"cannot decode {maps['color']}")
    small = cv2.resize(raw, (PBR_MEASURE_SIZE, PBR_MEASURE_SIZE), interpolation=cv2.INTER_AREA)
    rgb01 = small[:, :, ::-1].astype(np.float64) / 255.0
    linear_pixels = srgb_to_linear(rgb01).reshape(-1, 3)
    linear_mean = linear_pixels.mean(axis=0)
    linear_p99 = np.percentile(linear_pixels, 99, axis=0)
    albedo = linear_to_srgb(linear_mean)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    chroma = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)[:, :, 1:].reshape(-1, 2).astype(np.float64)
    chroma_spread = float(np.linalg.norm(chroma - chroma.mean(axis=0), axis=1).mean())
    hue, sat, val = colorsys.rgb_to_hsv(*(float(v) for v in albedo))
    stats = hazards.measure(maps["color"])

    rough_mean: float | None = None
    if "roughness" in maps:
        rough = cv2.imread(str(maps["roughness"]), cv2.IMREAD_GRAYSCALE)
        if rough is not None:
            rough_mean = round(float(rough.mean()) / 255.0, 4)

    verdicts: list[str] = []
    if stats["red_fraction"] > hazards.HAZARD_FRACTION:
        verdicts.append("red")
    if stats["dark_fraction"] > hazards.DARK_FRACTION_HAZARD:
        verdicts.append("dark")
    if stats["value_spread"] > hazards.VALUE_SPREAD_HAZARD:
        verdicts.append("patterned")
    if stats["mean_saturation"] > hazards.DECORATIVE_SATURATION:
        verdicts.append("decorative")
    tint_verdicts = [v for v in verdicts if v in ("dark", "patterned")]
    if chroma_spread >= MOTIF_CHROMA_SPREAD:
        tint_verdicts.append("motif")

    words = pbr_base_words(folder.name)
    tags = material_tags_for_words(words)
    for word in words:
        if word not in tags:
            tags.append(word)
    if val >= 0.7:
        tags.append("light")
    elif val <= 0.3:
        tags.append("dark_tone")
    if sat <= 0.12:
        tags.append("neutral")
    if rough_mean is not None:
        if rough_mean <= 0.35:
            tags.append("glossy")
        elif rough_mean >= 0.7:
            tags.append("matte")
    tile = DEFAULT_TILE_WORLD
    for tag in material_tags_for_words(words):
        if tag in TILE_WORLD_BY_TAG:
            tile = TILE_WORLD_BY_TAG[tag]
            break
    source, licence, url = read_provenance(folder)
    fine, aniso = render_scale_texture([cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY)], tile)
    relief, relief_aniso = 0.0, 0.0
    if "normal" in maps:
        normal = cv2.imread(str(maps["normal"]), cv2.IMREAD_UNCHANGED)
        if normal is not None and normal.ndim == 3:
            normal = normal.astype(np.float64) / (257.0 if normal.dtype == np.uint16 else 1.0)
            relief, relief_aniso = render_scale_texture([normal[..., 2], normal[..., 1]], tile)

    return PbrEntry(
        name=folder.name,
        maps={kind: path.name for kind, path in maps.items()},
        albedo_rgb=[int(round(float(v) * 255)) for v in albedo],
        albedo_linear=[round(float(v), 5) for v in linear_mean],
        albedo_linear_p99=[round(float(v), 5) for v in linear_p99],
        hue_deg=round(hue * 360.0, 2),
        saturation=round(sat, 4),
        value=round(val, 4),
        sat_p90=round(float(np.percentile(hsv[:, :, 1], 90)) / 255.0, 4),
        mean_saturation=stats["mean_saturation"],
        mean_value=stats["mean_value"],
        value_spread=stats["value_spread"],
        chroma_spread=round(chroma_spread, 2),
        dark_fraction=stats["dark_fraction"],
        red_fraction=stats["red_fraction"],
        roughness_mean=rough_mean,
        tile_world=tile,
        hazards=verdicts,
        tint_hazards=tint_verdicts,
        tintable=not tint_verdicts,
        tags=sorted(set(tags)),
        fine_contrast=round(fine, 2),
        anisotropy=round(aniso, 3),
        relief_fine=round(relief, 2),
        relief_anisotropy=round(relief_aniso, 3),
        ground_hazards=ground_verdicts(
            float(stats["value_spread"]),
            fine,
            aniso,
            relief,
            relief_aniso,
            metal="metal" in tags,
            roughness=rough_mean,
        ),
        source=source,
        licence=licence,
        url=url,
    )


def build_index(assets_root: Path) -> dict[str, Any]:
    """Scan an asset root and return the index document.

    Args:
        assets_root: Directory holding ``hdri/``, ``pbr/`` and optionally ``textures/``.

    Returns:
        The index (schema ``bench500-asset-index/v1``).
    """
    hdri_root = assets_root / "hdri"
    pbr_root = assets_root / "pbr"
    texture_root = assets_root / "textures"
    hdris: list[dict[str, Any]] = []
    pbrs: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []

    if hdri_root.is_dir():
        for path in sorted(hdri_root.iterdir()):
            if path.suffix.lower() not in HDRI_SUFFIXES or not usable_file(path):
                continue
            try:
                hdris.append(measure_hdri(path).to_dict())
            except (ValueError, cv2.error) as error:
                logger.warning("skip HDRI %s: %s", path.name, error)
                skipped.append({"kind": "hdri", "name": path.name, "reason": str(error)})
    else:
        logger.warning("no hdri/ under %s", assets_root)

    if pbr_root.is_dir():
        for folder in sorted(p for p in pbr_root.iterdir() if p.is_dir()):
            if folder.name.startswith("."):
                continue
            try:
                pbrs.append(measure_pbr(folder).to_dict())
            except (ValueError, cv2.error) as error:
                logger.warning("skip PBR set %s: %s", folder.name, error)
                skipped.append({"kind": "pbr", "name": folder.name, "reason": str(error)})
    else:
        logger.warning("no pbr/ under %s", assets_root)

    textures = []
    if texture_root.is_dir():
        textures = sorted(
            p.name
            for p in texture_root.iterdir()
            if usable_file(p) and p.suffix.lower() in IMAGE_SUFFIXES
        )

    return {
        "schema": SCHEMA,
        "measure": {
            "hdri_width": HDRI_MEASURE_WIDTH,
            "key_solid_angle_fraction": KEY_SOLID_ANGLE_FRACTION,
            "strength_scale": STRENGTH_SCALE,
            "strength_exponent": STRENGTH_EXPONENT,
            "strength_range": list(STRENGTH_RANGE),
            "pbr_size": PBR_MEASURE_SIZE,
            "hazard_gates": {
                "dark_value": hazards.DARK_VALUE_GATE,
                "dark_fraction": hazards.DARK_FRACTION_HAZARD,
                "value_spread": hazards.VALUE_SPREAD_HAZARD,
                "decorative_saturation": hazards.DECORATIVE_SATURATION,
                "red_fraction": hazards.HAZARD_FRACTION,
                "motif_chroma_spread": MOTIF_CHROMA_SPREAD,
            },
            "render_scale": {
                "render_px_world": round(RENDER_PX_WORLD, 6),
                "fine_sigma_px": FINE_SIGMA_PX,
                "stripe_anisotropy": STRIPE_ANISOTROPY,
                "stripe_fine": STRIPE_FINE,
                "noise_fine": NOISE_FINE,
                "flat_value_spread": FLAT_VALUE_SPREAD,
                "flat_relief_fine": FLAT_RELIEF_FINE,
                "mirror_roughness": MIRROR_ROUGHNESS,
            },
        },
        "hdri": hdris,
        "pbr": pbrs,
        "textures": {
            "selectable": False,
            "reason": "image-model generated photographs; this route forbids generative models",
            "files": textures,
        },
        "skipped": skipped,
    }


def write_index(index: dict[str, Any], out: Path) -> None:
    """Write the index as stable, sorted-key JSON."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--assets-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Build and write the asset index.

    Args:
        argv: Optional argument list (defaults to sys.argv).

    Returns:
        Process exit code: 0 on success, 1 when nothing selectable was found.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    index = build_index(args.assets_root)
    write_index(index, args.out)
    tintable = sum(1 for entry in index["pbr"] if entry["tintable"])
    logger.info(
        "indexed %d HDRIs, %d PBR sets (%d tintable), %d skipped -> %s",
        len(index["hdri"]),
        len(index["pbr"]),
        tintable,
        len(index["skipped"]),
        args.out,
    )
    return 0 if index["hdri"] and index["pbr"] else 1


if __name__ == "__main__":
    sys.exit(main())
