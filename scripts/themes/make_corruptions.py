"""Build deliberately damaged clips so a gate can be shown to catch what it claims to.

A gate that has only ever seen good clips is an assertion. Every verdict this project has
had to withdraw -- the reorg OOD "+0.059", the G-14 de-leak on byte-identical prompts --
came from an instrument nobody had handed a known-wrong input. So before any generated
clip is judged, ``gate_structure.py`` is run over these, and each corruption must be
caught by the measurement built for it while the null control stays clean.

Corruptions, and which verdict each is built to trigger:

``null``
    Re-encoded, otherwise untouched. **Must read OK.** This is the positive control: it
    measures what the h264 round-trip alone costs, so a gate that trips here is measuring
    the encoder, not the model.
``bg_drift``
    The static background is ramped in brightness across the clip, leaving the moving
    object alone -- a model slowly repainting a scene. Targets ``BACKGROUND_DRIFT``.
``bg_erase``
    A block of the static background is destroyed by a heavy blur -- structure gone, colour
    kept. This is the DiffusionRenderer failure mode (maze erased) and the one SSIM exists
    to catch. Targets ``BACKGROUND_MISMATCH``.
``bg_recolour``
    The static background is shifted by a constant per-channel offset: same structure, same
    temporal stability, different colour. Targets ``BACKGROUND_RECOLOUR``. The first
    calibration run proved why this needs its own verdict rather than riding on SSIM --
    SSIM is *designed* to be insensitive to a constant offset and moved by 0.0002.
``identity_smear``
    The moving object alone is ramped toward grey, the VACE-A14B G-12 failure ("the cart
    develops a black/white identity smear"). Targets ``IDENTITY_DRIFT``.

The moving-object mask is recomputed here from the clip's own temporal median rather than
imported from the gate, so a bug shared between the two cannot make a corruption
undetectable and a gate simultaneously blind to it.

Example:
    python scripts/themes/make_corruptions.py \
        --clip outputs/natural-realism-gallery/G-12/00/variants/solar_farm/arm_c.mp4 \
        --out-dir outputs/gate-calibration/G-12_solar_farm
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Must match gate_structure's notion of "this pixel moved", or the corruptions would be
# painted onto a different region than the one the gate measures.
MOVING_PIXEL_DELTA = 12.0

# Brightness ramp applied across the clip for bg_drift, in 0-255. Chosen a little above
# the gate's absolute floor so a caught corruption demonstrates headroom, not a hairline.
DRIFT_AMPLITUDE = 18.0

# Constant per-channel shift for bg_recolour, in 0-255. Temporally flat by construction.
REPAINT_SHIFT = (14.0, -10.0, 8.0)

# Side of the blurred block used by bg_erase, as a fraction of the frame. Large enough that
# the destroyed region is a meaningful part of the scene, small enough that the travel tube
# is not swallowed.
ERASE_FRAC = 0.35

# Gaussian sigma used to destroy structure inside that block.
ERASE_SIGMA = 21

# How far the moving object is pushed toward grey by the end of identity_smear, 0-1.
SMEAR_STRENGTH = 0.75

CORRUPTIONS = ("null", "bg_drift", "bg_erase", "bg_recolour", "identity_smear")

# What each corruption must provoke. The calibration run asserts against this table, so
# adding a corruption without stating its expected verdict is a hard error, not a silent
# extra clip nobody checks.
EXPECTED: dict[str, dict[str, str]] = {
    "null": {"background": "OK", "identity": "OK"},
    "bg_drift": {"background": "BACKGROUND_DRIFT"},
    "bg_erase": {"background": "BACKGROUND_MISMATCH"},
    "bg_recolour": {"background": "BACKGROUND_RECOLOUR"},
    "identity_smear": {"identity": "IDENTITY_DRIFT"},
}


def decode(clip: Path, destination: Path) -> list[Path]:
    """Decode a clip to PNG frames.

    Args:
        clip: Source video.
        destination: Directory to write frames into.

    Returns:
        Sorted list of frame paths.

    Raises:
        RuntimeError: If no frames were produced.
    """
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(clip),
            "-vsync",
            "0",
            str(destination / "frame_%05d.png"),
        ],
        check=True,
        capture_output=True,
    )
    frames = sorted(destination.glob("frame_*.png"))
    if not frames:
        raise RuntimeError(f"no frames decoded from {clip}")
    return frames


def encode(frames_dir: Path, output: Path, fps: int) -> None:
    """Encode PNG frames back into an h264 clip.

    Args:
        frames_dir: Directory holding ``frame_%05d.png``.
        output: Destination video path.
        fps: Frame rate to encode at.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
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
            str(frames_dir / "frame_%05d.png"),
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


def probe_fps(clip: Path) -> int:
    """Return a clip's frame rate, rounded to the nearest integer.

    Args:
        clip: Source video.

    Returns:
        Frames per second.
    """
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=avg_frame_rate",
            "-of",
            "csv=p=0",
            str(clip),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    numerator, _, denominator = result.stdout.strip().partition("/")
    return int(round(float(numerator) / float(denominator or 1)))


def moving_mask(frames: list[np.ndarray]) -> np.ndarray:
    """Return the per-frame masks of pixels that differ from the clip's temporal median.

    Args:
        frames: Decoded frames as float32 RGB arrays.

    Returns:
        Boolean array of shape (N, H, W); True where the moving object is.
    """
    median = np.median(np.stack(frames), axis=0)
    return np.stack([np.abs(f - median).max(axis=2) > MOVING_PIXEL_DELTA for f in frames])


def corrupt(clip: Path, kind: str, out_dir: Path) -> Path:
    """Write one corrupted copy of a clip.

    Args:
        clip: The reference clip to damage.
        kind: One of ``CORRUPTIONS``.
        out_dir: Directory to write the corrupted clip into.

    Returns:
        Path to the written clip.

    Raises:
        ValueError: If ``kind`` is not a known corruption.
    """
    if kind not in CORRUPTIONS:
        raise ValueError(f"unknown corruption {kind!r}")
    fps = probe_fps(clip)
    output = out_dir / f"{kind}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        source_dir = Path(tmp) / "src"
        target_dir = Path(tmp) / "dst"
        target_dir.mkdir(parents=True, exist_ok=True)
        paths = decode(clip, source_dir)
        frames = [
            cv2.cvtColor(cv2.imread(str(p), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB).astype(np.float32)
            for p in paths
        ]
        masks = moving_mask(frames) if kind != "null" else None
        for index, frame in enumerate(frames):
            damaged = frame.copy()
            if kind != "null" and masks is not None:
                moving = masks[index]
                static = ~moving
                ramp = index / max(1, len(frames) - 1)
                if kind == "bg_drift":
                    damaged[static] += DRIFT_AMPLITUDE * ramp
                elif kind == "bg_recolour":
                    damaged[static] += np.array(REPAINT_SHIFT, dtype=np.float32)
                elif kind == "bg_erase":
                    side = int(round(ERASE_FRAC * min(frame.shape[0], frame.shape[1])))
                    blurred = cv2.GaussianBlur(damaged, (0, 0), ERASE_SIGMA)
                    block = np.zeros(frame.shape[:2], dtype=bool)
                    block[:side, :side] = True
                    region = block & static
                    damaged[region] = blurred[region]
                elif kind == "identity_smear":
                    if moving.any():
                        patch = damaged[moving]
                        grey = patch.mean(axis=1, keepdims=True)
                        blend = SMEAR_STRENGTH * ramp
                        damaged[moving] = patch * (1.0 - blend) + grey * blend
            written = np.clip(damaged, 0, 255).astype(np.uint8)
            cv2.imwrite(
                str(target_dir / f"frame_{index + 1:05d}.png"),
                cv2.cvtColor(written, cv2.COLOR_RGB2BGR),
            )
        encode(target_dir, output, fps)
    return output


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kinds", nargs="*", default=list(CORRUPTIONS))
    return parser.parse_args()


def main() -> None:
    """Write the corruption battery for one clip."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    reference = args.out_dir / "reference.mp4"
    shutil.copy2(args.clip, reference)
    written = {}
    for kind in args.kinds:
        path = corrupt(args.clip, kind, args.out_dir)
        written[kind] = str(path)
        logger.info("wrote %s", path)
    manifest = {
        "source": str(args.clip),
        "reference": str(reference),
        "clips": written,
        "expected": {k: v for k, v in EXPECTED.items() if k in written},
    }
    (args.out_dir / "corruption_manifest.json").write_text(json.dumps(manifest, indent=2))
    logger.info("wrote %s", args.out_dir / "corruption_manifest.json")


if __name__ == "__main__":
    main()
