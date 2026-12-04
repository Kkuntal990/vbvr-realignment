#!/usr/bin/env python3
"""Paste O-17's answer pixels back into a realified clip, verbatim from the reference.

O-17 is subtractive colour mixing, and its mixed colour is **not physical**. The stored
latent state for sample 00 mixes (213, 78, 56) with (239, 120, 112) and labels the result
**(0, 144, 161)** -- red channel zero, from two parents whose red channel is the largest
of the three. No pigment model produces that. Four of the five O-17 samples have R = 0 in
the mixed patch, so this is the generator's convention, not a one-off.

That makes the answer patch uniquely hostile to any model told to be realistic. Asked to
"turn it into the real domain", Editto did what a realism prior must do with an impossible
colour: it removed it. Measured on the final frame of this clip, the reference's answer
region reads (135, 194, 195) and the Editto output reads (243, 242, 247) with a per-pixel
std of 0.2 -- flat blank paper. The pigment pools are gone and the label with them.

Hence the standing rule this script implements: **the mixed patch is COPIED, never
generated.** A realism pass may restyle the paper, the lighting and the grain; it may not
author the answer. Anything inside the answer region comes back bit-for-bit from the
reference we constructed analytically.

Three choices worth stating, because each changes the result:

**The mask comes from the reference, per frame.** Same rule as ``recomposite_tube``:
deviation above ``MOVING_PIXEL_DELTA`` from the reference's static background. The
reference is the clip whose foreground we placed analytically, so its answer footprint is
known rather than estimated -- and deriving it from the candidate would be circular, since
the candidate is exactly the clip that no longer has pigment to find.

**Prefer the real plate over the temporal median.** ``recomposite_tube`` takes the
background to be the reference's temporal median, which is only the background when the
object keeps moving. O-17's pools travel about one diameter and then sit merged, so they
occupy their own pixels for more than half the clip and the median absorbs them: measured
here, the median differs from the true plate over 4.7% of the frame, and the resulting
mask misses **40-85% of the real pigment** on mid-clip frames while over-covering the
corridor at the end. Since Arm C was composited over a static plate that is on disk and
sha256-pinned in ``arm_c.composition.json``, ``--plate`` uses that exact image and the
mask becomes the true footprint. The median stays the default so the script runs with no
side inputs, and the report always records which background was used.

**The mask core is hard; only the outside is feathered.** ``recomposite_tube`` blurs the
whole alpha, which is right when the goal is hiding a seam. It is wrong here: a blurred
edge blends candidate paper *into* the pigment and shifts the very colour being restored.
Alpha is pinned to 1 across the dilated mask and ramps to 0 only outward, so every answer
pixel is the reference's value and none of them is an average.

**Dilation is small.** ``recomposite_tube`` dilates 3% of the short side to allow for a
generated object drifting off the reference's silhouette. Nothing drifts here -- we are
restoring the reference onto its own coordinates -- so the dilation only has to cover the
wash's soft outer edge, and a generous one would needlessly paste back paper the realism
pass was allowed to change.

The visible cost is real and is reported, not hidden: the restored region carries the
reference's synthetic look while its surroundings carry Editto's, so the seam is findable
by eye. See ``--report``'s coverage figure for how much of the frame that is.

Example:
    V=outputs/natural-realism-gallery/O-17/00/variants/watercolour_paper
    python scripts/themes/restore_answer_patch.py \
        --reference $V/arm_c.mp4 \
        --candidate outputs/editto-smoke/O-17/editto_recomposited.mp4 \
        --plate $V/edited_plate.png \
        --output outputs/editto-smoke/O-17/editto_answer_restored.mp4 \
        --report outputs/editto-smoke/O-17/editto_answer_restored.json
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from recomposite_tube import MOVING_PIXEL_DELTA, decode, encode  # noqa: E402

logger = logging.getLogger(__name__)

# Dilation of the per-frame answer mask, as a fraction of the frame's short side. Small on
# purpose: the reference is being restored onto its own coordinates, so this only has to
# cover the pigment wash's soft outer edge.
DILATE_FRAC = 0.01

# Outward-only feather width, as a fraction of the short side. Softens the transition into
# the candidate's paper without letting candidate pixels bleed inward onto the answer.
FEATHER_FRAC = 0.006


def load_plate(plate: Path, size: int) -> np.ndarray:
    """Load the static composition plate as an RGB float32 frame.

    Args:
        plate: Path to the plate image.
        size: Square side to resize to.

    Returns:
        (size, size, 3) float32 RGB array.

    Raises:
        RuntimeError: If the image cannot be read.
    """
    image = cv2.imread(str(plate), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"could not read plate {plate}")
    if image.shape[0] != size or image.shape[1] != size:
        image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32)


def answer_alpha(
    reference: list[np.ndarray],
    index: int,
    background: np.ndarray,
    size: int,
    dilate_frac: float,
    feather_frac: float,
) -> np.ndarray:
    """Return a 0..1 alpha for the answer region of one reference frame.

    The alpha is exactly 1 over the dilated mask and ramps to 0 outside it, so pixels the
    mask claims are the reference's own values rather than a blend.

    Args:
        reference: Reference frames, RGB float32.
        index: Frame to build the mask for.
        background: The reference's static background -- its plate, or its temporal median.
        size: Frame side, used to scale dilation and feathering.
        dilate_frac: Dilation radius as a fraction of ``size``.
        feather_frac: Outward feather width as a fraction of ``size``.

    Returns:
        (H, W, 1) float32 alpha, 1 on the answer region.
    """
    deviation = np.abs(reference[index] - background).max(axis=2)
    mask = (deviation > MOVING_PIXEL_DELTA).astype(np.uint8)
    radius = max(1, int(round(dilate_frac * size)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    core = cv2.dilate(mask, kernel).astype(np.float32)
    feather = max(1, int(round(feather_frac * size)))
    ramp = cv2.GaussianBlur(core, (feather * 2 + 1, feather * 2 + 1), 0)
    # np.maximum keeps the core at exactly 1.0; the blur can only add coverage outside it.
    return np.clip(np.maximum(core, ramp), 0.0, 1.0)[:, :, None]


def patch_colour(frame: np.ndarray, mask: np.ndarray) -> list[float]:
    """Return the mean RGB of one frame inside a boolean mask.

    Args:
        frame: RGB float32 frame.
        mask: (H, W) boolean mask.

    Returns:
        Three-element mean RGB, or zeros if the mask is empty.
    """
    if not mask.any():
        return [0.0, 0.0, 0.0]
    return [round(float(value), 3) for value in frame[mask].mean(axis=0)]


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        Parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument(
        "--plate",
        type=Path,
        default=None,
        help="static composition plate; strongly preferred over the temporal median",
    )
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--size", type=int, default=0, help="0 = the candidate's native side")
    parser.add_argument("--dilate-frac", type=float, default=DILATE_FRAC)
    parser.add_argument("--feather-frac", type=float, default=FEATHER_FRAC)
    return parser.parse_args()


def native_side(video: Path) -> int:
    """Return a clip's decoded height in pixels.

    Args:
        video: Clip to probe.

    Returns:
        Height of the first video stream.
    """
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=height",
            "-of",
            "csv=p=0",
            str(video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(probe.stdout.strip().split(",")[0])


def main() -> None:
    """Restore one candidate's answer region from its reference."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    size = args.size or native_side(args.candidate)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference = decode(args.reference, root / "ref", size)
        candidate = decode(args.candidate, root / "cand", size)

    count = min(len(reference), len(candidate))
    if len(reference) != len(candidate):
        logger.info(
            "frame counts differ (reference %d, candidate %d); restoring the first %d",
            len(reference),
            len(candidate),
            count,
        )
    reference, candidate = reference[:count], candidate[:count]

    median = np.median(np.stack(reference), axis=0)
    if args.plate:
        background = load_plate(args.plate, size)
        contamination = float((np.abs(median - background).max(axis=2) > MOVING_PIXEL_DELTA).mean())
        logger.info(
            "using plate %s as the background; the temporal median is contaminated over "
            "%.2f%% of the frame",
            args.plate,
            100 * contamination,
        )
    else:
        background = median
        contamination = None
        logger.warning(
            "no --plate given; falling back to the temporal median, which O-17's dwelling "
            "pools contaminate -- expect an under-covered mask on mid-clip frames"
        )

    restored: list[np.ndarray] = []
    coverage: list[float] = []
    for index in range(count):
        alpha = answer_alpha(
            reference, index, background, size, args.dilate_frac, args.feather_frac
        )
        core = alpha[:, :, 0] >= 1.0
        coverage.append(float(core.mean()))
        frame = reference[index] * alpha + candidate[index] * (1.0 - alpha)
        # The whole point of this script is that masked pixels are the reference's own
        # values. Assert it rather than trust it: an earlier edit silently left the
        # composite on a different background than the report described, and the clip
        # looked plausible while the answer stayed destroyed.
        leak = float(np.abs(frame[core] - reference[index][core]).max()) if core.any() else 0.0
        if leak > 0.0:
            raise RuntimeError(
                f"frame {index}: masked pixels deviate from the reference by {leak:.4f}"
            )
        restored.append(frame)

    encode(restored, args.output, args.fps)
    mean_coverage = float(np.mean(coverage))
    logger.info(
        "wrote %s (%d frames, reference answer pixels cover %.2f%% of the frame on average)",
        args.output,
        count,
        100 * mean_coverage,
    )

    final = count - 1
    final_core = (
        answer_alpha(reference, final, background, size, args.dilate_frac, args.feather_frac)[
            :, :, 0
        ]
        >= 1.0
    )
    logger.info(
        "final-frame answer colour: reference %s, candidate %s, restored %s",
        patch_colour(reference[final], final_core),
        patch_colour(candidate[final], final_core),
        patch_colour(restored[final], final_core),
    )

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {
                    "reference": str(args.reference),
                    "candidate": str(args.candidate),
                    "output": str(args.output),
                    "frames": count,
                    "size": size,
                    "moving_pixel_delta": MOVING_PIXEL_DELTA,
                    "background": "plate" if args.plate else "temporal_median",
                    "plate": str(args.plate) if args.plate else None,
                    "median_contaminated_frac": (
                        None if contamination is None else round(contamination, 5)
                    ),
                    "dilate_frac": args.dilate_frac,
                    "feather_frac": args.feather_frac,
                    "mean_mask_coverage": round(mean_coverage, 5),
                    "max_mask_coverage": round(float(np.max(coverage)), 5),
                    "min_mask_coverage": round(float(np.min(coverage)), 5),
                    "final_frame_answer_rgb": {
                        "reference": patch_colour(reference[final], final_core),
                        "candidate": patch_colour(candidate[final], final_core),
                        "restored_pre_encode": patch_colour(restored[final], final_core),
                    },
                },
                indent=2,
            )
            + "\n"
        )


if __name__ == "__main__":
    main()
