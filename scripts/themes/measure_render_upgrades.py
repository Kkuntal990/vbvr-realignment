#!/usr/bin/env python3
"""Measure what the back-light and micro-bevel passes actually did.

Both are claims about realism, and this project has already shipped two realism features
that turned out to be null or backwards -- ``--wear`` measured marginal and in the wrong
direction where it was measurable at all, and ``--translucent-foliage`` was correct physics
with nothing to transmit.  Neither was measured before it shipped.  So each new pass gets a
number here, computed on paired renders that differ ONLY in the flag under test.

Two metrics, one per pass:

**Saturation, for the back-light.**  ``--back-light`` exists because O-17's transmissive
carriers MEASURED at 90th-percentile HSV saturation 52 (stained glass) and 63 (lighting
gels) against 121 and 140 for their reflective siblings -- less than half, because every
light in the rig is a front light.  The light table is supposed to close that gap, so
saturation over the coloured region is the test.  The 90th percentile rather than the mean:
the coloured elements are a small part of the frame and a mean is dominated by the
background either way.

**Edge-band contrast, for the micro-bevel.**  A bevel's whole visible effect is that an
edge catches a specular highlight instead of being a shading discontinuity, so the metric
is local contrast measured ONLY in a narrow band around detected edges.  Global contrast
would be swamped by the scene; a plain gradient magnitude would go UP for any change that
sharpens the image, bevel or not.

Both are read from ``final_frame.png``, never from a probe render: an earlier verification
here passed on an uncompressed probe and failed through h264, because chroma subsampling
severs thin features that survive in the source.

Usage::

    measure_render_upgrades.py --upgraded DIR --baseline DIR [--json OUT]
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Saturation floor for a pixel to count as part of a coloured element rather than as
# background.
#
# MEASURED, after 40 produced a false null.  At 40 the mask admitted 28.8% of an O-17 frame
# -- the "desaturated" tile ground sits at saturation 48-56, so the background outnumbered
# the coloured disc roughly twelve to one and the 90th percentile never reached the element
# at all.  Both arms read p90 = 56, which is the ground's saturation, and the light table
# looked like it had done nothing while the disc had visibly gone from muted teal to cyan.
#
# 80 is chosen from a plateau rather than picked: the masked fraction is 2.3% at 80, 2.3% at
# 120 and 2.2% at 160, i.e. the threshold sits in a gap with nothing in it, which is what a
# real separation between element and ground looks like.  MASKED_FRACTION_CEILING below is
# the guard that makes the same mistake self-announcing next time.
COLOUR_MASK_SATURATION = 80

# Above this fraction of the frame, the mask is picking up the background rather than the
# coloured elements and every statistic over it is about the ground.  Reported, not
# silently corrected: the right response is to look at the frame, not to move the floor
# until the number changes.
MASKED_FRACTION_CEILING = 0.10

# Half-width in pixels of the band around a detected edge that the bevel metric looks at.
# Wide enough to contain a highlight at this resolution, narrow enough to exclude the
# surfaces either side of the edge.
EDGE_BAND_PIXELS = 3


@dataclass
class PairMeasurement:
    """One variant measured in both arms.

    Attributes:
        family: VBVR family id.
        variant: Variant id.
        saturation_p90_baseline: 90th-percentile saturation over coloured pixels, baseline.
        saturation_p90_upgraded: The same for the upgraded arm.
        saturation_delta: Upgraded minus baseline.
        colour_pixels_baseline: How many pixels cleared the saturation floor, baseline.
        colour_pixels_upgraded: The same for the upgraded arm.
        value_p90_baseline: 90th-percentile brightness over coloured pixels, baseline.
        value_p90_upgraded: The same for the upgraded arm.
        value_delta: Upgraded minus baseline.
        masked_fraction: Largest share of either frame the colour mask claimed. Above
            MASKED_FRACTION_CEILING the mask is measuring the background, not the elements,
            and every other number in this row is about the ground.
        edge_contrast_baseline: Mean local contrast in the edge band, baseline.
        edge_contrast_upgraded: The same for the upgraded arm.
        edge_contrast_ratio: Upgraded over baseline; 1.0 is no change.
        hue_baseline: Circular mean hue over coloured pixels, baseline.
        hue_upgraded: The same for the upgraded arm.
        hue_shift: Shortest angular distance between the two, 0-90.
    """

    family: str
    variant: str
    saturation_p90_baseline: float
    saturation_p90_upgraded: float
    saturation_delta: float
    colour_pixels_baseline: int
    colour_pixels_upgraded: int
    value_p90_baseline: float
    value_p90_upgraded: float
    value_delta: float
    masked_fraction: float
    edge_contrast_baseline: float
    edge_contrast_upgraded: float
    edge_contrast_ratio: float
    hue_baseline: float
    hue_upgraded: float
    hue_shift: float

    def to_dict(self) -> dict[str, object]:
        """Return the measurement as a plain dict."""
        return asdict(self)


def colour_stats(image: np.ndarray) -> tuple[float, float, int]:
    """Return saturation, brightness and size of the coloured region.

    Brightness is measured alongside saturation because they are separable and the
    intervention under test moves them differently: a backlit filter reads as more vivid
    mostly because it is BRIGHTER, and HSV saturation of a bright cyan and a mid teal can
    be nearly identical.  Reporting only saturation would have called a large visible
    change a null.

    Args:
        image: BGR image.

    Returns:
        (90th-percentile saturation, 90th-percentile value, pixel count above the floor).
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = hsv[:, :, 1] >= COLOUR_MASK_SATURATION
    count = int(mask.sum())
    if count == 0:
        return 0.0, 0.0, 0
    return (
        float(np.percentile(hsv[:, :, 1][mask], 90)),
        float(np.percentile(hsv[:, :, 2][mask], 90)),
        count,
    )


def mean_hue(image: np.ndarray) -> float:
    """Return the circular mean hue over coloured pixels, in OpenCV's 0-179 units.

    Circular, not arithmetic: hue wraps, so a plain mean of reds straddling 0/179 returns
    cyan. This matters more than it sounds -- red is the single most common answer colour in
    VBVR and it is exactly the hue that sits on the wrap point.

    Args:
        image: BGR image.

    Returns:
        Mean hue, or -1.0 when no pixel clears the colour floor.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = hsv[:, :, 1] >= COLOUR_MASK_SATURATION
    if not mask.any():
        return -1.0
    angles = hsv[:, :, 0][mask].astype(np.float64) * (2.0 * np.pi / 180.0)
    mean = np.arctan2(np.sin(angles).mean(), np.cos(angles).mean())
    return float((mean % (2.0 * np.pi)) * (180.0 / (2.0 * np.pi)))


def hue_distance(first: float, second: float) -> float:
    """Return the shortest angular distance between two hues, in 0-179 units.

    Args:
        first: First hue, or -1.0 if undefined.
        second: Second hue, or -1.0 if undefined.

    Returns:
        Distance in 0-90, or -1.0 when either hue is undefined.
    """
    if first < 0 or second < 0:
        return -1.0
    delta = abs(first - second) % 180.0
    return min(delta, 180.0 - delta)


def edge_band_contrast(image: np.ndarray) -> float:
    """Return mean local contrast in a narrow band around detected edges.

    Edges are found on the BASELINE-independent Canny of this image alone, so the two arms
    are not forced onto a shared mask -- a bevel that creates a highlight should raise
    contrast on the edges it is already on, not move them.

    Args:
        image: BGR image.

    Returns:
        Mean of |Laplacian| over the edge band, or 0.0 if no edges were found.
    """
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(grey, 60, 160)
    kernel = np.ones((EDGE_BAND_PIXELS * 2 + 1, EDGE_BAND_PIXELS * 2 + 1), np.uint8)
    band = cv2.dilate(edges, kernel) > 0
    if not band.any():
        return 0.0
    laplacian = np.abs(cv2.Laplacian(grey.astype(np.float32), cv2.CV_32F))
    return float(laplacian[band].mean())


def find_clips(root: Path) -> dict[tuple[str, str], Path]:
    """Index a render root by (family, variant).

    Args:
        root: An output root written by the renderer.

    Returns:
        A mapping from (family, variant) to the clip directory holding final_frame.png.
    """
    found: dict[tuple[str, str], Path] = {}
    for frame in sorted(root.rglob("final_frame.png")):
        parts = frame.parent.parts
        # VERIFIED against a real render root, not assumed: the layout is
        # <root>/<family>/<sample>/variants/<variant>/final_frame.png. Reading it as
        # <family>/<variant>/<sample> instead simply finds nothing, and "no variant appears
        # in both arms" looks exactly like a failed render.
        if len(parts) < 4 or parts[-2] != "variants":
            continue
        family, variant = parts[-4], parts[-1]
        found.setdefault((family, variant), frame.parent)
    return found


def measure(upgraded_root: Path, baseline_root: Path) -> list[PairMeasurement]:
    """Measure every variant present in both arms.

    Args:
        upgraded_root: Output root rendered with the new flags.
        baseline_root: Output root rendered without them.

    Returns:
        One measurement per variant found in both, in sorted order.
    """
    upgraded = find_clips(upgraded_root)
    baseline = find_clips(baseline_root)
    shared = sorted(set(upgraded) & set(baseline))
    if not shared:
        raise SystemExit(
            f"No variant appears in both arms: upgraded has {sorted(upgraded)}, "
            f"baseline has {sorted(baseline)}"
        )
    results: list[PairMeasurement] = []
    for family, variant in shared:
        up = cv2.imread(str(upgraded[(family, variant)] / "final_frame.png"))
        base = cv2.imread(str(baseline[(family, variant)] / "final_frame.png"))
        if up is None or base is None:
            logger.warning("unreadable frame for %s/%s; skipping", family, variant)
            continue
        up_sat, up_value, up_count = colour_stats(up)
        base_sat, base_value, base_count = colour_stats(base)
        pixels = float(up.shape[0] * up.shape[1])
        masked_fraction = max(up_count, base_count) / pixels
        if masked_fraction > MASKED_FRACTION_CEILING:
            logger.warning(
                "%s/%s: colour mask claims %.1f%% of the frame; it is measuring the "
                "background, not the elements. Look at the frame before reading these "
                "numbers.",
                family,
                variant,
                masked_fraction * 100,
            )
        up_edge = edge_band_contrast(up)
        base_edge = edge_band_contrast(base)
        up_hue = mean_hue(up)
        base_hue = mean_hue(base)
        results.append(
            PairMeasurement(
                family=family,
                variant=variant,
                saturation_p90_baseline=round(base_sat, 2),
                saturation_p90_upgraded=round(up_sat, 2),
                saturation_delta=round(up_sat - base_sat, 2),
                value_p90_baseline=round(base_value, 2),
                value_p90_upgraded=round(up_value, 2),
                value_delta=round(up_value - base_value, 2),
                masked_fraction=round(masked_fraction, 4),
                colour_pixels_baseline=base_count,
                colour_pixels_upgraded=up_count,
                edge_contrast_baseline=round(base_edge, 3),
                edge_contrast_upgraded=round(up_edge, 3),
                edge_contrast_ratio=round(up_edge / base_edge, 4) if base_edge else 0.0,
                hue_baseline=round(base_hue, 2),
                hue_upgraded=round(up_hue, 2),
                hue_shift=round(hue_distance(base_hue, up_hue), 2),
            )
        )
    return results


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upgraded", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    results = measure(args.upgraded, args.baseline)
    header = (
        f"{'variant':22s} {'sat p90 base':>12s} {'up':>7s} {'delta':>8s} "
        f"{'edge x':>8s} {'d val':>7s} {'hue sh':>7s} {'mask%':>7s}"
    )
    print(header)
    print("-" * len(header))
    for item in results:
        print(
            f"{item.family + '/' + item.variant:22s} "
            f"{item.saturation_p90_baseline:12.1f} "
            f"{item.saturation_p90_upgraded:7.1f} "
            f"{item.saturation_delta:+8.1f} "
            f"{item.edge_contrast_ratio:8.3f} "
            f"{item.value_delta:+7.1f} "
            f"{item.hue_shift:7.2f} "
            f"{item.masked_fraction * 100:6.1f}%"
        )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps([r.to_dict() for r in results], indent=2))
        print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()
