"""Gate a candidate clip on the two things a generative pass silently breaks.

Every natural-domain clip we ship is built as an **edited static plate plus an analytic
RGBA foreground** (``arm_c.composition.json``: ``construction``). Two consequences follow,
and this gate is nothing more than those two consequences turned into measurements.

**1. The background is static by construction.** Outside the moving object's travel tube,
the reference clip's pixels are the same in every frame. A video model that repaints the
maze, regrows the corn, or drifts the felt will violate that, and no trajectory tracker
notices -- the agent can follow the exact route through a scene whose walls have moved.
This is the DiffusionRenderer failure mode (maze erased) and the Arm D failure mode
(softer, greener) measured as a number instead of an impression.

**2. The moving object has one appearance.** It is composited from a single sprite, so its
colour statistics are stable frame to frame. A model that re-imagines it every step
produces the identity smear the VACE-A14B smoke flagged by eye on G-12 ("the cart develops
a black/white identity smear"). No existing gate sees this: ``gate_trajectory`` asks only
*where* the agent is, ``gate_answer_colour`` asks only about the final frame's hue blobs.

Both measurements are **paired against the reference clip**, for the same reason the blind
A/B is paired: the instrument's own weakness then cancels. A candidate is judged by how
much worse it is than the deterministic composite, never against an absolute bar invented
here. The travel tube itself is derived from the *reference*, so a candidate cannot widen
its own tube to hide damage; the tube fraction is reported so a degenerate mask is visible.

Verdicts are per-measurement, never a single pass/fail, so a failure says which fix it
needs: ``BACKGROUND_DRIFT`` (the model is repainting the static scene), ``BACKGROUND_
MISMATCH`` (it repainted consistently -- a different scene, stable over time),
``BACKGROUND_RECOLOUR`` (same structure, different colour -- expected of a realify pass),
``IDENTITY_DRIFT`` (the moving object is being re-imagined), ``OK``, or ``UNMEASURABLE``.

Example:
    python scripts/themes/gate_structure.py \
        --candidate outputs/natural-vace-a14b-smoke/G-12/00/variants/solar_farm/vace_a14b.mp4 \
        --reference outputs/natural-realism-gallery/G-12/00/variants/solar_farm/arm_c.mp4 \
        --label G-12/solar_farm --report outputs/analysis/gate_structure.json
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Frames sampled per clip. The background claim is about every frame, but a static scene
# that survives 16 evenly spaced probes and drifts only between them is not a failure mode
# any diffusion model exhibits -- they drift monotonically, so the endpoints catch it.
DEFAULT_SAMPLES = 16

# A pixel is "moving" in the reference if it ever deviates from the reference's temporal
# median by more than this (0-255). Below the compositor's own antialiasing noise floor
# would put half the frame in the tube; well above it would leave the agent's soft shadow
# outside and score the candidate for reproducing a shadow it was never given.
MOVING_PIXEL_DELTA = 12.0

# The tube is dilated by this fraction of the frame's short side. A generative model does
# not place the agent to the pixel, and the penumbra of a re-rendered contact shadow is
# legitimately wider than ours; without margin the gate would fail clips for the shadow
# being *better*.
TUBE_DILATE_FRAC = 0.02

# Above this the tube is not a tube -- the reference itself moves nearly everywhere, so
# "outside the tube" has no statistical power and the background verdict is withheld.
MAX_TUBE_FRACTION = 0.60

# Background drift bars, as a multiple of the SAME measurement on the reference clip.
# Paired, so the compositor's own encode noise is the unit. A candidate three times
# noisier than a clip whose background is provably frozen is repainting.
BG_DRIFT_RATIO_BAR = 3.0

# ... but a ratio is meaningless when the reference denominator is ~0, so a candidate must
# also clear an absolute floor (0-255 mean abs deviation) before the ratio can condemn it.
BG_DRIFT_ABS_FLOOR = 2.0

# Structural agreement with the reference's background. SSIM is computed outside the tube
# only. 0.95 is the survey's stated bar for "scene structure unchanged outside the tube".
BG_SSIM_BAR = 0.95

# Mean absolute per-channel difference (0-255) to the reference outside the tube, above
# which the static scene has been wholesale recoloured -- the Arm D "softer, greener"
# failure. SSIM cannot see this: it is *designed* to be insensitive to a constant offset,
# and the calibration battery proved it (a (+14,-10,+8) shift moved SSIM by 0.0002). The
# bar is deliberately generous because a Class-R "realify" pass is *meant* to change
# appearance; this catches a different scene, not a nicer one. Answer-bearing colour is
# gate_answer_colour's job and is not re-litigated here.
BG_COLOUR_BAR = 6.0

# Identity drift bar, as a multiple of the reference's own. Unlike the background, the
# reference floor here is NOT encode noise -- a composited sprite still varies legitimately
# frame to frame through shading, specular highlights, motion blur and edge antialiasing
# over changing ground (measured: 5.98 on G-12's cart, 8.78 on O-15's ball). Calibration
# set this bar rather than intuition: the null control reads 0.99-1.00 and a severe smear
# (75% toward grey) reads 1.72, so 1.5 separates them with headroom on both sides. The 3.0
# borrowed from the background logic caught nothing -- a total identity collapse cannot
# treble a floor that is already dominated by legitimate variation.
#
# A uniform restyle does not trip this: the quantity is deviation ACROSS frames from the
# clip's own mean, so making the ball look like real resin in every frame moves it by zero.
# Only frame-to-frame inconsistency counts, which is exactly the failure being gated.
IDENTITY_RATIO_BAR = 1.5

# ...and a LOWER bound, because the bar above only catches damage in one direction. An object
# that is DELETED and replaced by flat background is not less consistent than the reference, it
# is far MORE consistent: O-17's erased pigment pools read a ratio of 0.0127, roughly 79x
# steadier than the reference, and sailed through a bar that only condemns values above 1.5.
# Total erasure passed exactly as cleanly as a perfect reproduction. A composited sprite does
# vary frame to frame through shading and antialiasing, so a candidate an order of magnitude
# steadier than that is not a better object -- it is an absent one.
IDENTITY_FLOOR_RATIO = 0.25

# Absolute floor for identity drift (mean descriptor deviation, 0-255) below which the
# ratio is not allowed to condemn a clip.
IDENTITY_ABS_FLOOR = 4.0

# Frames where the reference's moving object covers fewer pixels than this are skipped:
# a handful of pixels gives a colour descriptor made of edge antialiasing.
MIN_OBJECT_PIXELS = 40


@dataclass
class BackgroundReading:
    """What the static scene did outside the travel tube.

    Attributes:
        tube_fraction: Share of the frame the reference's travel tube covers.
        candidate_drift: Mean abs temporal deviation outside the tube, candidate.
        reference_drift: The same measurement on the reference clip.
        drift_ratio: candidate_drift / reference_drift, the paired quantity.
        ssim_to_reference: Mean SSIM against the reference, outside the tube.
        colour_delta: Mean abs per-channel difference to the reference, outside the tube.
    """

    tube_fraction: float
    candidate_drift: float
    reference_drift: float
    drift_ratio: float | None
    ssim_to_reference: float
    colour_delta: float

    def to_dict(self) -> dict[str, Any]:
        """Return the reading as a JSON-serialisable mapping."""
        return {
            "tube_fraction": round(self.tube_fraction, 5),
            "candidate_drift": round(self.candidate_drift, 4),
            "reference_drift": round(self.reference_drift, 4),
            "drift_ratio": None if self.drift_ratio is None else round(self.drift_ratio, 4),
            "ssim_to_reference": round(self.ssim_to_reference, 5),
            "colour_delta": round(self.colour_delta, 4),
        }


@dataclass
class IdentityReading:
    """How stable the moving object's appearance was across frames.

    Attributes:
        samples: Number of frames the agent patch was resolved in.
        candidate_drift: Mean per-channel deviation of the patch from its own mean.
        reference_drift: The same measurement on the reference clip.
        drift_ratio: candidate_drift / reference_drift, the paired quantity.
        patch_side: Retained at 0; the descriptor is taken over the object silhouette,
            not a square patch. Kept so older reports stay readable side by side.
    """

    samples: int
    candidate_drift: float
    reference_drift: float
    drift_ratio: float | None
    patch_side: int

    def to_dict(self) -> dict[str, Any]:
        """Return the reading as a JSON-serialisable mapping."""
        return {
            "samples": self.samples,
            "candidate_drift": round(self.candidate_drift, 4),
            "reference_drift": round(self.reference_drift, 4),
            "drift_ratio": None if self.drift_ratio is None else round(self.drift_ratio, 4),
            "patch_side": self.patch_side,
        }


@dataclass
class StructureVerdict:
    """The per-clip judgement, one verdict per measurement.

    Attributes:
        label: Human-readable clip identifier.
        candidate: Path to the clip being judged.
        reference: Path to the deterministic composite it is paired against.
        background_verdict: OK / BACKGROUND_DRIFT / BACKGROUND_MISMATCH /
            BACKGROUND_RECOLOUR / UNMEASURABLE.
        identity_verdict: OK / IDENTITY_DRIFT / IDENTITY_ABSENT / UNMEASURABLE.
        background: The background reading, when one could be taken.
        identity: The identity reading, when one could be taken.
        notes: Why a verdict was withheld or awarded.
    """

    label: str
    candidate: str
    reference: str
    background_verdict: str
    identity_verdict: str
    background: BackgroundReading | None = None
    identity: IdentityReading | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return the verdict as a JSON-serialisable mapping."""
        return {
            "label": self.label,
            "candidate": self.candidate,
            "reference": self.reference,
            "background_verdict": self.background_verdict,
            "identity_verdict": self.identity_verdict,
            "background": None if self.background is None else self.background.to_dict(),
            "identity": None if self.identity is None else self.identity.to_dict(),
            "notes": self.notes,
        }


def read_frames(video: Path, samples: int, size: int | None = None) -> np.ndarray:
    """Decode evenly spaced frames from a clip as float32 RGB.

    Frames are pulled with ffmpeg rather than cv2's VideoCapture because the clips are
    h264 in a container ffmpeg wrote, and cv2's decoder disagrees with ffmpeg about frame
    count on short clips -- a disagreement that would silently misalign the paired
    comparison.

    Args:
        video: Path to the clip.
        samples: Number of evenly spaced frames to return.
        size: Optional square side to resize to, for comparing clips of different sizes.

    Returns:
        Array of shape (samples, H, W, 3), float32 in 0-255.

    Raises:
        RuntimeError: If the clip could not be decoded or has no frames.
    """
    with tempfile.TemporaryDirectory() as tmp:
        destination = Path(tmp)
        command = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(video),
            "-vsync",
            "0",
            str(destination / "frame_%05d.png"),
        ]
        subprocess.run(command, check=True, capture_output=True)
        paths = sorted(destination.glob("frame_*.png"))
        if not paths:
            raise RuntimeError(f"no frames decoded from {video}")
        indices = np.linspace(0, len(paths) - 1, num=min(samples, len(paths)))
        frames = []
        for index in np.unique(indices.round().astype(int)):
            image = cv2.imread(str(paths[int(index)]), cv2.IMREAD_COLOR)
            if image is None:
                raise RuntimeError(f"failed to read frame {index} of {video}")
            # Compare BOTH axes, not just height. Checking only shape[0] left a
            # non-square frame whose height already matched entirely unresized -- an
            # 832x480 candidate sailed through against a square reference and blew up
            # downstream with a mask/array axis mismatch. Every clip the calibration
            # battery ever saw was square, so this stayed latent until a model returned
            # its own default aspect.
            if size is not None and (image.shape[0] != size or image.shape[1] != size):
                image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
            frames.append(cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32))
    return np.stack(frames)


def native_shape(video: Path) -> tuple[int, int]:
    """Return a clip's (width, height) in pixels.

    Args:
        video: Path to the clip.

    Returns:
        Tuple of width and height.
    """
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    w, h = result.stdout.strip().split(",")[:2]
    return int(w), int(h)


def native_size(video: Path) -> int:
    """Return a clip's frame height in pixels.

    Args:
        video: Path to the clip.

    Returns:
        Frame height.
    """
    result = subprocess.run(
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
    return int(result.stdout.strip().split(",")[0])


def travel_tube(reference: np.ndarray, dilate_frac: float = TUBE_DILATE_FRAC) -> np.ndarray:
    """Return the mask of pixels the reference clip's moving object ever touches.

    The reference is a static plate plus a moving foreground, so a pixel that deviates
    from the temporal median at any sampled frame belongs to the moving object, its
    shadow, or its trail. Dilating that union gives the tube everything outside of which
    the scene is provably frozen.

    Args:
        reference: Frames of the reference clip, (N, H, W, 3) float32.
        dilate_frac: Dilation radius as a fraction of the frame's short side.

    Returns:
        Boolean mask of shape (H, W); True inside the tube.
    """
    median = np.median(reference, axis=0)
    deviation = np.abs(reference - median).max(axis=3).max(axis=0)
    mask = (deviation > MOVING_PIXEL_DELTA).astype(np.uint8)
    radius = max(1, int(round(dilate_frac * min(reference.shape[1], reference.shape[2]))))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    return cv2.dilate(mask, kernel).astype(bool)


def temporal_drift(frames: np.ndarray, mask: np.ndarray) -> float:
    """Return the mean absolute temporal deviation of masked pixels.

    Args:
        frames: Clip frames, (N, H, W, 3) float32.
        mask: Boolean mask of shape (H, W); True where the measurement applies.

    Returns:
        Mean absolute deviation from the temporal median, 0-255. Zero if the mask is empty.
    """
    if not mask.any():
        return 0.0
    selected = frames[:, mask, :]
    median = np.median(selected, axis=0)
    return float(np.abs(selected - median).mean())


def masked_ssim(left: np.ndarray, right: np.ndarray, mask: np.ndarray) -> float:
    """Return mean SSIM between two frames, restricted to a mask.

    SSIM is computed on the full greyscale frames with the standard 11x11 Gaussian window
    and then averaged over the mask, rather than on a cropped bounding box: cropping would
    let the window straddle the tube boundary and score the agent's own pixels.

    Args:
        left: First frame, (H, W, 3) float32.
        right: Second frame, (H, W, 3) float32.
        mask: Boolean mask of shape (H, W); True where SSIM is averaged.

    Returns:
        Mean SSIM over the mask, or 1.0 if the mask is empty.
    """
    if not mask.any():
        return 1.0
    a = cv2.cvtColor(left.astype(np.float32), cv2.COLOR_RGB2GRAY)
    b = cv2.cvtColor(right.astype(np.float32), cv2.COLOR_RGB2GRAY)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_a = cv2.GaussianBlur(a, (11, 11), 1.5)
    mu_b = cv2.GaussianBlur(b, (11, 11), 1.5)
    mu_a2, mu_b2, mu_ab = mu_a * mu_a, mu_b * mu_b, mu_a * mu_b
    sigma_a = cv2.GaussianBlur(a * a, (11, 11), 1.5) - mu_a2
    sigma_b = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mu_b2
    sigma_ab = cv2.GaussianBlur(a * b, (11, 11), 1.5) - mu_ab
    numerator = (2 * mu_ab + c1) * (2 * sigma_ab + c2)
    denominator = (mu_a2 + mu_b2 + c1) * (sigma_a + sigma_b + c2)
    return float((numerator / denominator)[mask].mean())


def agent_masks(reference: np.ndarray) -> np.ndarray:
    """Return the per-frame silhouette of the moving object in the reference clip.

    The silhouette comes from the reference, not the candidate, because the reference is
    the clip whose foreground we placed ourselves. Sampling the candidate inside the
    reference's silhouette is what makes the identity measurement paired -- and it
    deliberately does not care whether the candidate's agent is *there*; that is
    ``gate_trajectory``'s question, and conflating the two would let one failure mask the
    other. A displaced agent will read as identity drift here too, which is why the two
    verdicts are reported side by side rather than combined.

    Using the silhouette rather than a square patch is what makes the measurement about
    the object at all: a 51 px box centred on the agent is mostly the ground it is driving
    over, and the calibration battery measured that background at 8.68 -- large enough to
    bury a total identity collapse (8.54) underneath it.

    Args:
        reference: Frames of the reference clip, (N, H, W, 3) float32.

    Returns:
        Boolean array of shape (N, H, W); True on the moving object.
    """
    median = np.median(reference, axis=0)
    return np.stack(
        [np.abs(frame - median).max(axis=2) > MOVING_PIXEL_DELTA for frame in reference]
    )


def colour_descriptor(pixels: np.ndarray) -> np.ndarray:
    """Return a chroma-aware colour descriptor for a set of pixels.

    Saturation is carried alongside the channel means because the failure this gate exists
    to catch -- an object smearing toward black and white -- barely moves the mean. Greying
    a pixel toward the mean of its own channels preserves that mean by construction, so a
    mean-only descriptor is blind to exactly the corruption it is built for. Saturation
    collapses to zero instead.

    Args:
        pixels: Pixel values of shape (K, 3), float32 in 0-255.

    Returns:
        Length-4 descriptor: mean R, G, B and mean saturation, all on a 0-255 scale.
    """
    mean = pixels.mean(axis=0)
    high = pixels.max(axis=1)
    low = pixels.min(axis=1)
    saturation = np.where(high > 1e-6, (high - low) / np.maximum(high, 1e-6), 0.0)
    return np.array([mean[0], mean[1], mean[2], saturation.mean() * 255.0])


def identity_drift(frames: np.ndarray, masks: np.ndarray) -> tuple[float, int]:
    """Return how much the moving object's colour wanders across frames.

    Args:
        frames: Clip frames, (N, H, W, 3) float32.
        masks: Per-frame object silhouettes from the reference clip, (N, H, W) bool.

    Returns:
        Tuple of (mean descriptor deviation from its across-frame mean, frames resolved).
    """
    descriptors = []
    for frame, mask in zip(frames, masks):
        if int(mask.sum()) < MIN_OBJECT_PIXELS:
            continue
        descriptors.append(colour_descriptor(frame[mask]))
    if len(descriptors) < 3:
        return 0.0, len(descriptors)
    stacked = np.stack(descriptors)
    return float(np.abs(stacked - stacked.mean(axis=0)).mean()), len(descriptors)


def gate_clip(
    candidate: Path,
    reference: Path,
    label: str,
    samples: int = DEFAULT_SAMPLES,
) -> StructureVerdict:
    """Judge one candidate clip against its deterministic reference.

    Args:
        candidate: The clip under test.
        reference: The Arm C composite for the same item.
        label: Human-readable identifier for the report.
        samples: Frames sampled from each clip.

    Returns:
        The per-clip verdict.
    """
    verdict = StructureVerdict(
        label=label,
        candidate=str(candidate),
        reference=str(reference),
        background_verdict="UNMEASURABLE",
        identity_verdict="UNMEASURABLE",
    )
    # Compare at the SMALLER of the two resolutions, downscaling the reference rather than
    # upscaling the candidate. Measured, and it is not a nicety: round-tripping the
    # reference through 512 and back -- no model, identical content -- costs SSIM 0.747 on
    # G-12 and 0.873 on O-15, both under the 0.95 bar. Upscaling a 512 candidate against a
    # 1024 reference therefore condemns it for resampling loss, and the four VACE-A14B
    # clips were all labelled BACKGROUND_MISMATCH by an instrument measuring exactly that.
    size = min(native_size(reference), native_size(candidate))
    reference_frames = read_frames(reference, samples, size=size)
    candidate_frames = read_frames(candidate, samples, size=size)
    if candidate_frames.shape[0] != reference_frames.shape[0]:
        count = min(candidate_frames.shape[0], reference_frames.shape[0])
        verdict.notes.append(
            f"frame counts differ ({candidate_frames.shape[0]} vs "
            f"{reference_frames.shape[0]}); compared the first {count} samples"
        )
        candidate_frames = candidate_frames[:count]
        reference_frames = reference_frames[:count]
    verdict.notes.append(f"compared at {size}px, the smaller of the two native resolutions")
    cand_w, cand_h = native_shape(candidate)
    ref_w, ref_h = native_shape(reference)
    if abs(cand_w / cand_h - ref_w / ref_h) > 0.01:
        verdict.notes.append(
            f"ASPECT MISMATCH: candidate is {cand_w}x{cand_h} against a {ref_w}x{ref_h} "
            f"reference; both were squared to {size}px to be comparable, so geometry in "
            f"the candidate is distorted relative to the reference"
        )

    tube = travel_tube(reference_frames)
    tube_fraction = float(tube.mean())
    outside = ~tube

    if tube_fraction > MAX_TUBE_FRACTION:
        verdict.notes.append(
            f"travel tube covers {tube_fraction:.2f} of the frame, over the "
            f"{MAX_TUBE_FRACTION:.2f} bar; background has no statistical power here"
        )
    else:
        candidate_drift = temporal_drift(candidate_frames, outside)
        reference_drift = temporal_drift(reference_frames, outside)
        ratio = None if reference_drift <= 0.0 else candidate_drift / reference_drift
        ssim = float(
            np.mean(
                [masked_ssim(c, r, outside) for c, r in zip(candidate_frames, reference_frames)]
            )
        )
        colour_delta = float(
            np.mean(
                [
                    np.abs(c[outside] - r[outside]).mean()
                    for c, r in zip(candidate_frames, reference_frames)
                ]
            )
        )
        verdict.background = BackgroundReading(
            tube_fraction=tube_fraction,
            candidate_drift=candidate_drift,
            reference_drift=reference_drift,
            drift_ratio=ratio,
            ssim_to_reference=ssim,
            colour_delta=colour_delta,
        )
        drifting = (
            candidate_drift > BG_DRIFT_ABS_FLOOR
            and ratio is not None
            and ratio > BG_DRIFT_RATIO_BAR
        )
        if drifting:
            verdict.background_verdict = "BACKGROUND_DRIFT"
            verdict.notes.append(
                f"static scene moves {ratio:.1f}x more than the reference "
                f"({candidate_drift:.2f} vs {reference_drift:.2f} mean abs deviation)"
            )
        elif ssim < BG_SSIM_BAR:
            verdict.background_verdict = "BACKGROUND_MISMATCH"
            verdict.notes.append(
                f"background is temporally stable but structurally different from the "
                f"reference (SSIM {ssim:.3f} < {BG_SSIM_BAR})"
            )
        elif colour_delta > BG_COLOUR_BAR:
            verdict.background_verdict = "BACKGROUND_RECOLOUR"
            verdict.notes.append(
                f"background keeps its structure but is recoloured ({colour_delta:.2f} mean "
                f"abs channel difference > {BG_COLOUR_BAR}); expected of a realify pass, "
                f"and admissible only while gate_answer_colour still passes"
            )
        else:
            verdict.background_verdict = "OK"

    masks = agent_masks(reference_frames)
    resolved = int(sum(1 for mask in masks if int(mask.sum()) >= MIN_OBJECT_PIXELS))
    if resolved < 3:
        verdict.notes.append("moving object not resolved in the reference; identity skipped")
    else:
        candidate_drift, count = identity_drift(candidate_frames, masks)
        reference_drift, _ = identity_drift(reference_frames, masks)
        ratio = None if reference_drift <= 0.0 else candidate_drift / reference_drift
        verdict.identity = IdentityReading(
            samples=count,
            candidate_drift=candidate_drift,
            reference_drift=reference_drift,
            drift_ratio=ratio,
            patch_side=0,
        )
        smearing = (
            candidate_drift > IDENTITY_ABS_FLOOR
            and ratio is not None
            and ratio > IDENTITY_RATIO_BAR
        )
        erased = ratio is not None and ratio < IDENTITY_FLOOR_RATIO
        if erased:
            verdict.identity_verdict = "IDENTITY_ABSENT"
            verdict.notes.append(
                f"moving object's appearance is {1 / max(ratio, 1e-6):.0f}x MORE constant than "
                f"the reference ({candidate_drift:.2f} vs {reference_drift:.2f}); a composited "
                f"sprite is never this steady, so the object is most likely gone"
            )
        elif smearing:
            verdict.identity_verdict = "IDENTITY_DRIFT"
            verdict.notes.append(
                f"moving object's appearance wanders {ratio:.1f}x more than the reference "
                f"({candidate_drift:.2f} vs {reference_drift:.2f} mean descriptor deviation)"
            )
        else:
            verdict.identity_verdict = "OK"
    return verdict


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True, action="append")
    parser.add_argument("--reference", type=Path, required=True, action="append")
    parser.add_argument("--label", type=str, required=True, action="append")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    parser.add_argument("--report", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    """Run the structure gate over one or more paired clips."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    if not len(args.candidate) == len(args.reference) == len(args.label):
        raise SystemExit("--candidate, --reference and --label must be repeated equally")
    verdicts = []
    for candidate, reference, label in zip(args.candidate, args.reference, args.label):
        verdict = gate_clip(candidate, reference, label, samples=args.samples)
        logger.info(
            "%s background=%s identity=%s",
            label,
            verdict.background_verdict,
            verdict.identity_verdict,
        )
        verdicts.append(verdict)
    report = {
        "gate": "structure",
        "bars": {
            "bg_drift_ratio": BG_DRIFT_RATIO_BAR,
            "bg_drift_abs_floor": BG_DRIFT_ABS_FLOOR,
            "bg_ssim": BG_SSIM_BAR,
            "bg_colour": BG_COLOUR_BAR,
            "identity_ratio": IDENTITY_RATIO_BAR,
            "identity_floor_ratio": IDENTITY_FLOOR_RATIO,
            "identity_abs_floor": IDENTITY_ABS_FLOOR,
            "max_tube_fraction": MAX_TUBE_FRACTION,
        },
        "items": [verdict.to_dict() for verdict in verdicts],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2))
    logger.info("wrote %s", args.report)


if __name__ == "__main__":
    main()
