"""Flag scanned materials whose albedo would steal a colour-keyed answer.

Several VBVR evaluators locate the answer by taking the largest contour of a colour --
red for the annotation families. That makes the natural scene's own materials an
answer-stealing hazard, and the hazard is invisible from the material's NAME: `Fabric054`
reads as neutral linen and is in fact an 83%-red tartan, which put a red tablecloth under
G-161's plates and made the cloth outvote the marker on 3 of 5 samples.

This checks the albedo directly, so a variant's palette is a measured property rather than
an assumption. Run it before adding a variant to any colour-keyed family.

Example::

    python scripts/themes/audit_material_hazards.py --pbr-root assets/theme-real-v3/pbr
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# The evaluators' own red gate, copied so this measures what they measure.
RED_LOWER_1, RED_UPPER_1 = np.array([0, 100, 100]), np.array([10, 255, 255])
RED_LOWER_2, RED_UPPER_2 = np.array([160, 100, 100]), np.array([180, 255, 255])

# Above this fraction of red pixels the material can produce a contour larger than a
# marker and must not be used in a red-keyed family. The band between the two is worth a
# look: a small red fleck is harmless on a big surface but not on a small prop.
HAZARD_FRACTION = 0.005
WATCH_FRACTION = 0.0005

# Saturation gate used by the non-colour-keyed detectors (O-65's, for one). Reported
# alongside because a material can be safe for red and still wreck a saturation detector.
SATURATION_GATE = 30

# THE SECOND HAZARD CLASS: an albedo too dark to be tinted anywhere useful.
#
# `tint` MULTIPLIES the base colour, so a dark map cannot be lifted -- tinting a near-black
# wood toward honey yields a slightly-less-black wood. This file already existed when
# CLAUDE.md recorded "Wood067 measures V=55 and renders near-black", and it did not catch
# it, because it only ever asked about RED. It has now let the same class through twice
# more: Wood067 chosen first for a carrom bed and a picture frame, and Tiles074 -- 48.3% of
# its map below V=60 -- chosen for a pale pool floor, which rendered as a black-and-cream
# chequerboard.
#
# Two separate reads, because the failures differ. A uniformly dark map is unusable at any
# tint; a HIGH-VARIANCE map is a pattern (chequer, tartan) whose dark half survives tinting
# even when the mean looks acceptable.
DARK_VALUE_GATE = 60
DARK_FRACTION_HAZARD = 0.20
DARK_FRACTION_WATCH = 0.05
# A map whose value standard deviation exceeds this is patterned rather than textured, and
# its extremes matter more than its mean.
VALUE_SPREAD_HAZARD = 45.0

# A map this saturated is DECORATIVE -- a printed motif rather than a surface. Tiles101 is
# the case that added this: pale (mean V 222.6, 0.0% dark, so both value gates passed it)
# and covered in a large blue delft motif, which turned a drained swimming pool into a
# piece of porcelain. Its mean saturation is 52.7, and this file already measured that and
# printed it without gating on it. Measuring a signal is not the same as using it.
DECORATIVE_SATURATION = 45.0


def albedo_path(directory: Path) -> Path | None:
    """Pick a material's base-colour map.

    Args:
        directory: Material folder.

    Returns:
        Path to the albedo image, or None.
    """
    # Skip macOS AppleDouble stubs. `._Tiles101_1K-JPG_Color.jpg` is a 163-byte resource
    # fork that sorts BEFORE the real file and carries a .jpg suffix, so it is picked first
    # and cv2.imread returns None -- which then fails inside cv2.resize with an assertion
    # about an empty size, several frames removed from the actual cause. The renderer
    # already filters these; this script did not.
    images = [
        p
        for p in directory.iterdir()
        if p.suffix.lower() in {".jpg", ".jpeg", ".png"} and not p.name.startswith("._")
    ]
    if not images:
        return None
    preferred = [
        p for p in images if any(k in p.name for k in ("Color", "COL", "albedo", "Albedo"))
    ]
    return sorted(preferred or images)[0]


def measure(path: Path, size: int = 256) -> dict[str, float]:
    """Measure a material's red content and saturation.

    Args:
        path: Albedo image.
        size: Square size to sample at.

    Returns:
        Measured fractions.
    """
    raw = cv2.imread(str(path))
    if raw is None:
        raise ValueError(f"{path} is not a readable image")
    image = cv2.resize(raw, (size, size))
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, RED_LOWER_1, RED_UPPER_1) | cv2.inRange(hsv, RED_LOWER_2, RED_UPPER_2)
    saturated = (hsv[:, :, 1] > SATURATION_GATE) & (hsv[:, :, 2] > SATURATION_GATE)
    value = hsv[:, :, 2].astype(float)
    return {
        "red_fraction": round(float(red.mean()) / 255.0, 6),
        "saturated_fraction": round(float(saturated.mean()), 4),
        "mean_saturation": round(float(hsv[:, :, 1].mean()), 1),
        "mean_value": round(float(value.mean()), 1),
        "value_spread": round(float(value.std()), 1),
        "dark_fraction": round(float((value < DARK_VALUE_GATE).mean()), 4),
    }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbr-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    """Audit every material under --pbr-root."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    rows = []
    for directory in sorted(p for p in args.pbr_root.iterdir() if p.is_dir()):
        path = albedo_path(directory)
        if path is None:
            continue
        stats = measure(path)
        # Red first: it steals an answer outright, which is worse than looking wrong.
        if stats["red_fraction"] > HAZARD_FRACTION:
            verdict = "RED_HAZARD"
        elif stats["dark_fraction"] > DARK_FRACTION_HAZARD:
            verdict = "DARK_HAZARD"
        elif (
            stats["value_spread"] > VALUE_SPREAD_HAZARD
            or stats["mean_saturation"] > DECORATIVE_SATURATION
        ):
            verdict = "PATTERN_HAZARD"
        elif stats["red_fraction"] > WATCH_FRACTION or stats["dark_fraction"] > DARK_FRACTION_WATCH:
            verdict = "WATCH"
        else:
            verdict = "OK"
        rows.append({"material": directory.name, "verdict": verdict, **stats})

    # Sorted by severity then by how dark, so the unusable materials head the list rather
    # than being buried under every material with a red fleck in it.
    order = {"RED_HAZARD": 0, "DARK_HAZARD": 1, "PATTERN_HAZARD": 2, "WATCH": 3, "OK": 4}
    rows.sort(key=lambda r: (order[r["verdict"]], -r["dark_fraction"], -r["red_fraction"]))
    for row in rows:
        if row["verdict"] != "OK":
            logger.warning(
                "%-18s %-14s red=%.3f%%  dark=%.1f%%  V=%.0f+-%.0f  saturated=%.1f%%",
                row["material"],
                row["verdict"],
                100 * row["red_fraction"],
                100 * row["dark_fraction"],
                row["mean_value"],
                row["value_spread"],
                100 * row["saturated_fraction"],
            )
    hazards = [r["material"] for r in rows if r["verdict"].endswith("HAZARD")]
    logger.info("%d materials audited, %d unusable: %s", len(rows), len(hazards), hazards)

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {
                    "hazard_fraction": HAZARD_FRACTION,
                    "watch_fraction": WATCH_FRACTION,
                    "red_hazards": hazards,
                    "materials": rows,
                },
                indent=2,
            )
            + "\n"
        )
        logger.info("wrote %s", args.report)


if __name__ == "__main__":
    main()
