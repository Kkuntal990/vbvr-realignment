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
# background.  The natural grounds here are deliberately desaturated, so this cleanly
# separates the answer-bearing region without needing a per-variant mask.
COLOUR_MASK_SATURATION = 40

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
        edge_contrast_baseline: Mean local contrast in the edge band, baseline.
        edge_contrast_upgraded: The same for the upgraded arm.
        edge_contrast_ratio: Upgraded over baseline; 1.0 is no change.
    """

    family: str
    variant: str
    saturation_p90_baseline: float
    saturation_p90_upgraded: float
    saturation_delta: float
    colour_pixels_baseline: int
    colour_pixels_upgraded: int
    edge_contrast_baseline: float
    edge_contrast_upgraded: float
    edge_contrast_ratio: float

    def to_dict(self) -> dict[str, object]:
        """Return the measurement as a plain dict."""
        return asdict(self)


def saturation_p90(image: np.ndarray) -> tuple[float, int]:
    """Return 90th-percentile saturation over coloured pixels, and how many there were.

    Restricted to pixels above the colour floor so a change in how much of the frame the
    background occupies cannot masquerade as a change in how saturated the elements are.

    Args:
        image: BGR image.

    Returns:
        (90th-percentile saturation, count of pixels above the floor). The percentile is
        0.0 when nothing clears the floor.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1]
    mask = saturation >= COLOUR_MASK_SATURATION
    count = int(mask.sum())
    if count == 0:
        return 0.0, 0
    return float(np.percentile(saturation[mask], 90)), count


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
        # Layout is <root>/<family>/<variant>/<sample>/final_frame.png.
        if len(parts) < 4:
            continue
        family, variant = parts[-3], parts[-2]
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
        up_sat, up_count = saturation_p90(up)
        base_sat, base_count = saturation_p90(base)
        up_edge = edge_band_contrast(up)
        base_edge = edge_band_contrast(base)
        results.append(
            PairMeasurement(
                family=family,
                variant=variant,
                saturation_p90_baseline=round(base_sat, 2),
                saturation_p90_upgraded=round(up_sat, 2),
                saturation_delta=round(up_sat - base_sat, 2),
                colour_pixels_baseline=base_count,
                colour_pixels_upgraded=up_count,
                edge_contrast_baseline=round(base_edge, 3),
                edge_contrast_upgraded=round(up_edge, 3),
                edge_contrast_ratio=round(up_edge / base_edge, 4) if base_edge else 0.0,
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
    header = f"{'variant':22s} {'sat p90 base':>12s} {'up':>7s} {'delta':>8s} {'edge x':>8s}"
    print(header)
    print("-" * len(header))
    for item in results:
        print(
            f"{item.family + '/' + item.variant:22s} "
            f"{item.saturation_p90_baseline:12.1f} "
            f"{item.saturation_p90_upgraded:7.1f} "
            f"{item.saturation_delta:+8.1f} "
            f"{item.edge_contrast_ratio:8.3f}"
        )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps([r.to_dict() for r in results], indent=2))
        print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()
