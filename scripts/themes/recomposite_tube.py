"""Keep a generated clip's pixels only where the object is, and the plate everywhere else.

The Editto smoke measured a specific failure: the model binds to the control video and
holds the moving object's identity, but it repaints the *static* scene while doing so --
O-15's background drifted 1899x more than its reference, which is frozen by construction.

Nothing about that requires a better model. The background is static because we built it
that way, and we still hold the exact plate, so the model's output is only ever wanted
inside the moving object's footprint. This composites on that basis: candidate pixels
inside a per-frame, feathered object mask; reference pixels everywhere else.

Two choices worth stating, because both change the answer:

**Per-frame masks, not the union tube.** ``gate_structure.travel_tube`` unions every frame
so that a candidate cannot hide damage anywhere the object ever goes. That is right for
judging and wrong for compositing -- unioning would keep the model's repainted texture
along the whole corridor. Here each frame keeps only where the object is *at that frame*.

**The mask comes from the reference.** It is the clip whose foreground we placed, so its
object footprint is known rather than estimated. A consequence worth being explicit about:
if the candidate's object has drifted away from the reference's position, this composite
will paste background over it and cut the object out. That is a visible, checkable failure
rather than a silent one, and ``gate_trajectory`` is the instrument for it.

Example:
    python scripts/themes/recomposite_tube.py \
        --reference outputs/natural-realism-gallery/O-15/00/variants/billiards_table/arm_c.mp4 \
        --candidate outputs/editto-smoke/O-15/editto.mp4 \
        --output outputs/editto-smoke/O-15/editto_recomposited.mp4
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Must match gate_structure's notion of "this pixel moved", or the composite would keep a
# different region than the gate measures.
MOVING_PIXEL_DELTA = 12.0

# Dilation of the per-frame object mask, as a fraction of the frame's short side. The
# generated object does not land pixel-exact on the reference's silhouette and its contact
# shadow is legitimately softer, so the kept region has to be a little generous.
DILATE_FRAC = 0.03

# Feather width as a fraction of the short side. A hard mask edge shows as a cutout seam
# because the model shifts global tone; blurring the alpha hides the transition.
FEATHER_FRAC = 0.015


def decode(video: Path, destination: Path, size: int) -> list[np.ndarray]:
    """Decode a clip to a list of RGB float32 frames at a square size.

    Args:
        video: Source clip.
        destination: Scratch directory for extracted PNGs.
        size: Square side to resize each frame to.

    Returns:
        List of (size, size, 3) float32 arrays.

    Raises:
        RuntimeError: If no frames were decoded.
    """
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(video),
            "-vsync",
            "0",
            str(destination / "f_%05d.png"),
        ],
        check=True,
        capture_output=True,
    )
    paths = sorted(destination.glob("f_*.png"))
    if not paths:
        raise RuntimeError(f"no frames decoded from {video}")
    frames = []
    for path in paths:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image.shape[0] != size or image.shape[1] != size:
            image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        frames.append(cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32))
    return frames


def object_alpha(
    reference: list[np.ndarray],
    index: int,
    median: np.ndarray,
    size: int,
    dilate_frac: float = DILATE_FRAC,
    feather_frac: float = FEATHER_FRAC,
    erode_px: int = 0,
) -> np.ndarray:
    """Return a feathered 0..1 alpha for the moving object in one reference frame.

    Args:
        reference: Reference frames.
        index: Frame to build the mask for.
        median: Temporal median of the reference, i.e. its static background.
        size: Frame side, used to scale dilation and feathering.

    Returns:
        (H, W, 1) float32 alpha, 1 on the object.
    """
    deviation = np.abs(reference[index] - median).max(axis=2)
    mask = (deviation > MOVING_PIXEL_DELTA).astype(np.uint8)
    if erode_px > 0:
        mask = cv2.erode(mask, np.ones((2 * erode_px + 1, 2 * erode_px + 1), np.uint8))
    radius = int(round(dilate_frac * size))
    if radius > 0:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
        mask = cv2.dilate(mask, kernel)
    feather = max(1, int(round(feather_frac * size)) | 1)
    alpha = cv2.GaussianBlur(mask.astype(np.float32), (feather * 2 + 1, feather * 2 + 1), 0)
    return np.clip(alpha, 0.0, 1.0)[:, :, None]


def encode(frames: list[np.ndarray], output: Path, fps: int) -> None:
    """Write frames back out as h264.

    Args:
        frames: RGB float32 frames.
        output: Destination path.
        fps: Frame rate.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for index, frame in enumerate(frames):
            cv2.imwrite(
                str(stage / f"f_{index + 1:05d}.png"),
                cv2.cvtColor(np.clip(frame, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR),
            )
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(stage / "f_%05d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "16",
                str(output),
            ],
            check=True,
            capture_output=True,
        )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--size", type=int, default=0, help="0 = the candidate's native side")
    parser.add_argument(
        "--dilate-frac",
        type=float,
        default=DILATE_FRAC,
        help=(
            "Margin kept around the object, as a fraction of the short side. A generous "
            "margin imports whatever the model painted AROUND the object -- a diffusion "
            "bloom halo lands here and gets composited onto a clean plate as a glow that "
            "does not belong. Tighten toward 0 to keep only the object itself."
        ),
    )
    parser.add_argument("--feather-frac", type=float, default=FEATHER_FRAC)
    parser.add_argument(
        "--erode-px",
        type=int,
        default=0,
        help=(
            "Shrink the mask by this many pixels before dilation, excluding the object's "
            "own soft edge."
        ),
    )
    return parser.parse_args()


def main() -> None:
    """Composite one candidate against its reference plate."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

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
            str(args.candidate),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    size = args.size or int(probe.stdout.strip().split(",")[0])

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference = decode(args.reference, root / "ref", size)
        candidate = decode(args.candidate, root / "cand", size)

    count = min(len(reference), len(candidate))
    if len(reference) != len(candidate):
        logger.info(
            "frame counts differ (reference %d, candidate %d); compositing the first %d",
            len(reference),
            len(candidate),
            count,
        )
    reference, candidate = reference[:count], candidate[:count]

    median = np.median(np.stack(reference), axis=0)
    composited = []
    coverage = []
    for index in range(count):
        alpha = object_alpha(
            reference,
            index,
            median,
            size,
            dilate_frac=args.dilate_frac,
            feather_frac=args.feather_frac,
            erode_px=args.erode_px,
        )
        coverage.append(float(alpha.mean()))
        composited.append(candidate[index] * alpha + reference[index] * (1.0 - alpha))

    encode(composited, args.output, args.fps)
    logger.info(
        "wrote %s (%d frames, model pixels cover %.1f%% of the frame on average)",
        args.output,
        count,
        100 * float(np.mean(coverage)),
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
                    "mean_model_coverage": round(float(np.mean(coverage)), 5),
                    "max_model_coverage": round(float(np.max(coverage)), 5),
                    "dilate_frac": DILATE_FRAC,
                    "feather_frac": FEATHER_FRAC,
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
