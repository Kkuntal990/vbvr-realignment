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


def albedo_path(directory: Path) -> Path | None:
    """Pick a material's base-colour map.

    Args:
        directory: Material folder.

    Returns:
        Path to the albedo image, or None.
    """
    images = [p for p in directory.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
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
    image = cv2.resize(cv2.imread(str(path)), (size, size))
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, RED_LOWER_1, RED_UPPER_1) | cv2.inRange(hsv, RED_LOWER_2, RED_UPPER_2)
    saturated = (hsv[:, :, 1] > SATURATION_GATE) & (hsv[:, :, 2] > SATURATION_GATE)
    return {
        "red_fraction": round(float(red.mean()) / 255.0, 6),
        "saturated_fraction": round(float(saturated.mean()), 4),
        "mean_saturation": round(float(hsv[:, :, 1].mean()), 1),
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
        verdict = (
            "RED_HAZARD"
            if stats["red_fraction"] > HAZARD_FRACTION
            else "WATCH"
            if stats["red_fraction"] > WATCH_FRACTION
            else "OK"
        )
        rows.append({"material": directory.name, "verdict": verdict, **stats})

    rows.sort(key=lambda r: -r["red_fraction"])
    for row in rows:
        if row["verdict"] != "OK":
            logger.warning(
                "%-18s %-11s red=%.3f%%  saturated=%.1f%%",
                row["material"],
                row["verdict"],
                100 * row["red_fraction"],
                100 * row["saturated_fraction"],
            )
    hazards = [r["material"] for r in rows if r["verdict"] == "RED_HAZARD"]
    logger.info("%d materials audited, %d RED_HAZARD: %s", len(rows), len(hazards), hazards)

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
