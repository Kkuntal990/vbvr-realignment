#!/usr/bin/env python3
"""Analytic motion prefix: the first N frames of the opening motion, composited from the plate.

``docs/model-family-decision.md`` section 2.3 ranks a motion prefix second behind
best-of-N: MAGI-1 scores v2v 48.4 against i2v 30.2 in one family on one benchmark, so a
few frames of real motion are worth roughly as much as doubling the physics prior.  Cosmos3
accepts at most **5** conditioning frames (verified from the model card: "Video: ... Max
number of frames = 5"), which is exactly latent indexes 0 and 1 of a Wan VAE at temporal
compression 4 (frame 0, then frames 1-4).

These frames are deliberately crude.  They are a *boundary condition* that the generator
overwrites from frame N onward and that post-processing trims; the Class-1 composite's
"exact but lifeless" defect is irrelevant in a prefix.  Nothing here invents motion: every
pose comes from the abstract twin's stored latent state through
``ccnf_make_natural_controls.build_frames``, which is the same builder the gate battery's
natural POSITIVE control uses.  This module only re-times it and slices the opening.

Two decisions that are not obvious and are measured rather than assumed:

* **The composite is built at the GENERATOR's time base, not Goal Force's.**  The twin's
  schedule is stored as fractions of a clip, and the Goal Force contract is 81 frames at
  15 fps = 5.4 s.  Rendering those fractions into a 189-frame clip would silently slow the
  motion by 1.46x.  So the builder is run over ``round(duration_s * fps)`` frames and the
  wall-clock rate of the motion is preserved across backends.
* **The slice starts at motion ONSET, not at frame 0.**  Measured on O-24: the twin's fall
  begins at fraction 0.173, i.e. frame 14 of 81, so a naive ``frames[:5]`` is five identical
  plates -- a prefix that tells the generator "nothing moves".  ``motion_onset`` finds the
  first frame that actually differs from the plate and the slice starts one frame earlier,
  so prefix frame 0 is still the plate (which is what the G1 anchor gate requires) and
  frames 1..N-1 carry the opening of the motion.

Example:
    python scripts/natural_alt/render_prefix_frames.py \\
        --input-root outputs/natural-alt/input --fps 24 --frames 5
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_make_natural_controls import build_frames  # noqa: E402
from gate_ccnf import ItemInputs, load_inputs  # noqa: E402

logger = logging.getLogger(__name__)

# Cosmos3-Nano model card, "Input Size and Length limits": "Video: ... Max number of
# frames = 5."  Other backends may take fewer; none of the surveyed ones take more.
MAX_PREFIX_FRAMES = 5
DEFAULT_PREFIX_FRAMES = 5

# The Goal Force contract the twin schedule was authored against
# (docs/natural-route-alt.md step 5): NUM_FRAMES = 81, saved at 15 fps.
SOURCE_FPS = 15.0
SOURCE_FRAMES = 81
SOURCE_DURATION_S = SOURCE_FRAMES / SOURCE_FPS

# Mean absolute BGR difference against frame 0 that counts as "the motion has started".
# The composite is exact affine warping of plate pixels, so a moved object shifts the mean
# by whole units; 0.05 is far above resampling noise and far below one moved domino.
ONSET_MAD = 0.05

PREFIX_DIR = "prefix"
MANIFEST_NAME = "prefix_manifest.json"


@dataclass
class PrefixResult:
    """What ``render_prefix_frames`` produced, and every choice it made to produce it."""

    family: str
    variant: str
    num_frames: int
    fps: float
    duration_s: float
    total_frames: int
    onset_index: int
    start_index: int
    padded_frames: int
    onset_threshold: float
    frame_mad: list[float]
    builder_meta: dict[str, Any] = field(default_factory=dict)
    frame_paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialise for ``prefix_manifest.json`` and for a backend's provenance block."""
        return {
            "family": self.family,
            "variant": self.variant,
            "num_frames": self.num_frames,
            "fps": self.fps,
            "duration_s": self.duration_s,
            "total_frames": self.total_frames,
            "onset_index": self.onset_index,
            "start_index": self.start_index,
            "padded_frames": self.padded_frames,
            "onset_threshold": self.onset_threshold,
            "frame_mad": self.frame_mad,
            "builder_meta": self.builder_meta,
            "frame_paths": self.frame_paths,
            "source": "render_prefix_frames",
        }


def mean_abs_diff(a: np.ndarray, b: np.ndarray) -> float:
    """Mean absolute per-channel difference between two same-shaped uint8 images."""
    return float(np.mean(np.abs(a.astype(np.int16) - b.astype(np.int16))))


def motion_onset(frames: Sequence[np.ndarray], threshold: float = ONSET_MAD) -> int:
    """Index of the first frame that differs from frame 0 by more than ``threshold``.

    Returns ``len(frames)`` when nothing ever moves, which the caller must treat as a
    degenerate item rather than silently prefixing five copies of the plate.
    """
    for index in range(1, len(frames)):
        if mean_abs_diff(frames[index], frames[0]) > threshold:
            return index
    return len(frames)


def total_frames_for(fps: float, duration_s: float, num_frames: int) -> int:
    """Composite length that puts ``duration_s`` of twin motion on a ``fps`` time base."""
    if fps <= 0:
        raise ValueError(f"fps must be positive, got {fps}")
    if duration_s <= 0:
        raise ValueError(f"duration_s must be positive, got {duration_s}")
    return max(num_frames + 1, int(round(duration_s * fps)))


def bgr_to_pil(frame: np.ndarray) -> Image.Image:
    """Convert one OpenCV BGR frame to a PIL RGB image (backends want PIL)."""
    return Image.fromarray(np.ascontiguousarray(frame[:, :, ::-1]))


def render_prefix_frames(
    input_dir: Path | str,
    num_frames: int = DEFAULT_PREFIX_FRAMES,
    fps: float = 24.0,
    duration_s: float = SOURCE_DURATION_S,
    onset_threshold: float = ONSET_MAD,
    inputs: ItemInputs | None = None,
) -> tuple[list[Image.Image], PrefixResult]:
    """Render the opening ``num_frames`` of an item's analytic motion as PIL RGB frames.

    Args:
        input_dir: prepared item directory (``images/plate.png`` + ``layout.json``).
        num_frames: how many prefix frames to return; capped at ``MAX_PREFIX_FRAMES``.
        fps: the generator's frame rate, which sets the composite's time base.
        duration_s: wall-clock duration the twin schedule spans (Goal Force's 5.4 s).
        onset_threshold: mean-abs-diff above which a frame counts as moved.
        inputs: already-loaded item inputs, to avoid re-reading the plate.

    Returns:
        The prefix frames and a :class:`PrefixResult` recording every choice made.

    Raises:
        ValueError: if ``num_frames`` is out of range, or the composite never moves.
    """
    if num_frames < 1:
        raise ValueError(f"num_frames must be >= 1, got {num_frames}")
    if num_frames > MAX_PREFIX_FRAMES:
        raise ValueError(
            f"num_frames={num_frames} exceeds MAX_PREFIX_FRAMES={MAX_PREFIX_FRAMES}; "
            "Cosmos3 accepts at most 5 conditioning frames and no surveyed backend takes more"
        )
    item = load_inputs(Path(input_dir)) if inputs is None else inputs
    total = total_frames_for(fps, duration_s, num_frames)
    frames, builder_meta = build_frames(item, total)

    onset = motion_onset(frames, onset_threshold)
    if onset >= len(frames):
        raise ValueError(
            f"{item.family}: the analytic composite never moves over {total} frames "
            f"(mad <= {onset_threshold} everywhere) -- the prefix would be {num_frames} "
            "copies of the plate, which conditions the generator to hold still"
        )
    # One frame BEFORE onset, so prefix frame 0 is still the plate and the G1 anchor holds.
    start = max(0, onset - 1)
    window = frames[start : start + num_frames]
    padded = num_frames - len(window)
    if padded > 0:  # motion ended inside the window; hold the last pose
        window = list(window) + [window[-1]] * padded

    mad = [mean_abs_diff(f, item.plate) for f in window]
    result = PrefixResult(
        family=item.family,
        variant=item.variant,
        num_frames=num_frames,
        fps=float(fps),
        duration_s=float(duration_s),
        total_frames=total,
        onset_index=onset,
        start_index=start,
        padded_frames=padded,
        onset_threshold=float(onset_threshold),
        frame_mad=[round(v, 4) for v in mad],
        builder_meta=builder_meta,
    )
    logger.info(
        "%s: prefix %d frames from index %d (onset %d of %d at %.1f fps), mad %s",
        item.family,
        num_frames,
        start,
        onset,
        total,
        fps,
        result.frame_mad,
    )
    return [bgr_to_pil(f) for f in window], result


def write_prefix(
    input_dir: Path | str,
    num_frames: int = DEFAULT_PREFIX_FRAMES,
    fps: float = 24.0,
    duration_s: float = SOURCE_DURATION_S,
    force: bool = False,
) -> tuple[list[Path], PrefixResult]:
    """Render a prefix and write ``prefix/prefix_XX.png`` plus ``prefix/<manifest>``.

    An existing prefix whose manifest matches the requested ``num_frames``/``fps`` is kept
    unless ``force`` is set, so a resumed run does not re-render.
    """
    input_dir = Path(input_dir)
    out_dir = input_dir / PREFIX_DIR
    manifest_path = out_dir / MANIFEST_NAME
    if manifest_path.exists() and not force:
        stored = json.loads(manifest_path.read_text())
        same = stored.get("num_frames") == num_frames and float(stored.get("fps", 0)) == fps
        paths = [out_dir / Path(p).name for p in stored.get("frame_paths", [])]
        if same and paths and all(p.exists() for p in paths):
            logger.info("%s: kept existing prefix (%d frames)", input_dir.name, len(paths))
            return paths, PrefixResult(**_manifest_to_kwargs(stored))

    frames, result = render_prefix_frames(input_dir, num_frames, fps, duration_s)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for index, frame in enumerate(frames):
        path = out_dir / f"prefix_{index:02d}.png"
        frame.save(path)
        paths.append(path)
    result.frame_paths = [str(p) for p in paths]
    manifest_path.write_text(json.dumps(result.to_dict(), indent=2) + "\n")
    logger.info("%s: wrote %d prefix frames to %s", input_dir.name, len(paths), out_dir)
    return paths, result


def _manifest_to_kwargs(stored: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct :class:`PrefixResult` kwargs from a stored manifest dict."""
    fields = {
        "family",
        "variant",
        "num_frames",
        "fps",
        "duration_s",
        "total_frames",
        "onset_index",
        "start_index",
        "padded_frames",
        "onset_threshold",
        "frame_mad",
        "builder_meta",
        "frame_paths",
    }
    return {k: v for k, v in stored.items() if k in fields}


def parse_args() -> argparse.Namespace:
    """CLI arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input-root", type=Path, default=Path("outputs/natural-alt/input"))
    parser.add_argument("--family", nargs="*", help="restrict to these families")
    parser.add_argument("--frames", type=int, default=DEFAULT_PREFIX_FRAMES)
    parser.add_argument("--fps", type=float, default=24.0, help="the generator's frame rate")
    parser.add_argument(
        "--duration",
        type=float,
        default=SOURCE_DURATION_S,
        help="wall-clock seconds the twin schedule spans (Goal Force: 81/15 = 5.4)",
    )
    parser.add_argument("--force", action="store_true", help="re-render even if a prefix exists")
    return parser.parse_args()


def main() -> int:
    """Render prefixes for every prepared item under ``--input-root``."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    dirs = sorted(p for p in args.input_root.iterdir() if (p / "layout.json").exists())
    if args.family:
        dirs = [d for d in dirs if d.name in args.family]
    if not dirs:
        logger.error("no prepared items under %s", args.input_root)
        return 1
    failures = 0
    for input_dir in dirs:
        try:
            paths, result = write_prefix(
                input_dir, args.frames, args.fps, args.duration, args.force
            )
        except Exception as exc:  # noqa: BLE001 - one bad family must not stop the rest
            logger.error("%s: prefix FAILED (%s)", input_dir.name, exc)
            failures += 1
            continue
        logger.info(
            "%s -> %d frames, onset %d/%d, mad %s",
            input_dir.name,
            len(paths),
            result.onset_index,
            result.total_frames,
            result.frame_mad,
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
