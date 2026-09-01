#!/usr/bin/env python3
"""Decide whether a Cosmos-Transfer clip kept its answer, and repair it where that is legal.

Cosmos restyles appearance. It is never told which pixels carry the label -- ``mask_path``
gates where a *control* applies, not where generation happens -- so every generated clip
arrives with its answer unverified. This is the step that decides what ships.

**The distinction that governs everything here: not every answer can be restored.**

An answer that lives in a *localised region* can be composited back verbatim, because the
region is known analytically and pasting it changes nothing else:

* ``O-17`` -- the mixed colour patch. Its value is **non-physical** (4 of 5 samples label
  the mix with R = 0 from two red-dominant parents), so a model told to be realistic will
  "correct" it. Measured on the Editto arm: the answer region went from (135, 194, 195) to
  flat blank paper at (243, 242, 247), std 0.2. Restoring is mandatory, not optional.
* ``G-168`` -- the drawn marker ring.

An answer that is *distributed over the whole clip* cannot be restored, and pretending
otherwise would be dishonest:

* ``O-15`` (where the ball travelled), ``O-39`` (which route was taken), ``O-24`` (which
  dominoes fell). Restoring these would mean pasting back the entire scene, which is just
  discarding the generation. So they are **verify-only**: if Cosmos moved the ball, the
  clip is REJECTED, never repaired.

A family whose rejection rate approaches 1.0 is evidence the route is wrong for it. It is
not licence to loosen the gate.

Example::

    python scripts/themes/gate_cosmos_output.py \\
        --generated /outputs/cosmos-transfer/out-v1 \\
        --reference /outputs/theme-smoke/cosmos-in \\
        --manifest /outputs/cosmos-transfer/inputs-v1/prepare_report.json \\
        --output /outputs/cosmos-transfer/final-v1 \\
        --report /outputs/analysis/cosmos_gate_v1.json
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Families whose answer occupies a known region and can therefore be composited back.
RESTORABLE = {"O-17", "G-168"}

# Families whose answer is the motion or the arrangement itself. Nothing local to paste.
VERIFY_ONLY = {"O-15", "O-39", "O-24"}

# A pixel counts as part of the answer footprint when it deviates from the reference's
# static background by more than this. Same rule the O-17 restore uses.
MOVING_PIXEL_DELTA = 18

# How far the generated clip may drift from the reference INSIDE the answer footprint
# before a verify-only family is rejected. Deliberately generous on colour (the whole
# point is a restyle) and strict on position, which is what the evaluators score.
MAX_CENTROID_SHIFT_PIXELS = 12.0
MAX_FOOTPRINT_IOU_LOSS = 0.35

# Cosmos may return a different length than it was given. A clip that lost frames lost
# part of the outcome with them.
FRAME_COUNT_TOLERANCE = 0


@dataclass
class Verdict:
    """The gate's decision for one clip."""

    family: str
    sample: str
    variant: str
    verdict: str
    mode: str
    reasons: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    output: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "sample": self.sample,
            "variant": self.variant,
            "verdict": self.verdict,
            "mode": self.mode,
            "reasons": self.reasons,
            "metrics": {k: round(v, 4) for k, v in self.metrics.items()},
            "output": self.output,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    return parser.parse_args()


def decode(path: Path) -> list[np.ndarray]:
    """Read every frame of a clip."""
    capture = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    return frames


def background_frames(reference: list[np.ndarray]) -> np.ndarray:
    """Stack the frames a background median should be estimated from.

    Every clip is padded to Cosmos's 93-frame chunk by REPEATING ITS FINAL FRAME. Left in,
    that hold dominates a temporal median: the median becomes the final state, the answer
    in the final frame stops deviating from it, and a median-based mask misses precisely
    the frame the answer lives in. Measured on the real O-17 output -- the restored disc
    came back as the generated grey rather than the reference teal.

    So trailing duplicates are dropped first. This is our own padding artifact, not a
    property of the source render.

    Args:
        reference: Frames of the deterministic render.

    Returns:
        The frames to estimate a background from, as an int16 stack.
    """
    end = len(reference)
    while end > 2 and np.array_equal(reference[end - 1], reference[end - 2]):
        end -= 1
    return np.stack(reference[:end]).astype(np.int16)


def answer_footprint(reference: list[np.ndarray]) -> np.ndarray:
    """Find the pixels the answer occupies, from the REFERENCE clip.

    Derived from the reference and never from the candidate: the candidate is exactly the
    clip whose answer may have been destroyed, so asking it where its answer is would be
    circular. The reference is the clip we placed analytically, so its footprint is known.

    Args:
        reference: Frames of the deterministic render.

    Returns:
        A boolean HxW mask, true where anything moved across the clip.
    """
    stack = np.stack(reference).astype(np.int16)
    background = np.median(background_frames(reference), axis=0)
    deviation = np.abs(stack - background).max(axis=3).max(axis=0)
    return deviation > MOVING_PIXEL_DELTA


def centroid(mask: np.ndarray) -> tuple[float, float] | None:
    """Centre of mass of a boolean mask, or None if it is empty."""
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    return float(xs.mean()), float(ys.mean())


def compare_footprints(
    reference: list[np.ndarray], candidate: list[np.ndarray], footprint: np.ndarray
) -> tuple[dict[str, float], list[str]]:
    """Measure whether the candidate's moving content sits where the reference's did.

    This is the verify-only test. It deliberately does NOT compare colour: a restyle is
    supposed to change colour, and rejecting on that would reject every success. It
    compares *where things are*, which is what the evaluators score.

    Args:
        reference: Deterministic render frames.
        candidate: Generated frames.
        footprint: Where the reference's answer lives.

    Returns:
        Metrics, and a list of failure reasons (empty when the clip passes).
    """
    reasons: list[str] = []
    metrics: dict[str, float] = {}

    candidate_mask = answer_footprint(candidate)
    intersection = float(np.logical_and(footprint, candidate_mask).sum())
    union = float(np.logical_or(footprint, candidate_mask).sum())
    iou = intersection / union if union else 0.0
    metrics["footprint_iou"] = iou
    if iou < 1.0 - MAX_FOOTPRINT_IOU_LOSS:
        reasons.append(f"moving-content footprint IoU {iou:.3f} against the reference")

    before, after = centroid(footprint), centroid(candidate_mask)
    if before is None or after is None:
        reasons.append("one clip has no moving content at all")
        return metrics, reasons
    shift = float(np.hypot(after[0] - before[0], after[1] - before[1]))
    metrics["centroid_shift_px"] = shift
    if shift > MAX_CENTROID_SHIFT_PIXELS:
        reasons.append(f"moving content shifted {shift:.1f}px from the reference")
    return metrics, reasons


def per_frame_masks(reference: list[np.ndarray]) -> list[np.ndarray]:
    """Where the answer sits in EACH frame, rather than anywhere across the clip.

    ``answer_footprint`` returns one mask for the whole clip, which is the union of every
    position the answer ever occupies. For a static marker that is the answer's outline;
    for a MOVING answer it is the swept path. Measured on O-17: the travelling disc makes
    that union 12.6% of the frame, and restoring through it pastes a ragged band of the
    reference's fabric across a clip that had been restyled correctly.

    So the mask has to be per frame: this frame's deviation from the static background.

    Args:
        reference: Frames of the deterministic render.

    Returns:
        One boolean HxW mask per frame.
    """
    stack = np.stack(reference).astype(np.int16)
    background = np.median(background_frames(reference), axis=0)
    return [(np.abs(frame - background).max(axis=2) > MOVING_PIXEL_DELTA) for frame in stack]


def restore_region(
    reference: list[np.ndarray], candidate: list[np.ndarray], footprint: np.ndarray
) -> list[np.ndarray]:
    """Paste the reference's answer pixels back over the candidate, verbatim.

    The mask core is HARD -- no feathering inside it. Blending would average reference
    pixels with generated ones and shift the very colour being restored, which for O-17
    is the label itself.

    ``footprint`` is accepted for the static case and as a fallback, but the paste is
    driven by PER-FRAME masks: see ``per_frame_masks`` for why the clip-wide union is the
    wrong shape once the answer moves.

    Args:
        reference: Deterministic render frames.
        candidate: Generated frames, same length.
        footprint: Clip-wide answer footprint, used only if a frame's own mask is empty.

    Returns:
        Candidate frames with the answer region replaced.
    """
    restored = []
    for source, generated, mask in zip(reference, candidate, per_frame_masks(reference)):
        if not mask.any():
            mask = footprint
        merged = generated.copy()
        merged[mask] = source[mask]
        restored.append(merged)
    return restored


def encode(frames: list[np.ndarray], output: Path, fps: int = 16) -> None:
    """Write frames back out as an mp4."""
    output.parent.mkdir(parents=True, exist_ok=True)
    height, width = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    for frame in frames:
        writer.write(frame)
    writer.release()


def gate_clip(entry: dict[str, Any], args: argparse.Namespace) -> Verdict:
    """Verify -- and where legal, repair -- one generated clip."""
    family, sample, variant = entry["family"], entry["sample"], entry["variant"]
    mode = "restore" if family in RESTORABLE else "verify"
    result = Verdict(family=family, sample=sample, variant=variant, verdict="REJECT", mode=mode)

    # Compare against the PREPARED input, not the original render. prepare fits every
    # clip to Cosmos's 93-frame chunk -- holding a short clip's final frame, resampling a
    # long one -- so the original and the submitted clip have different lengths and
    # different frame timing. Gating against the original would fail the frame-count
    # check on every resampled clip and misalign the footprint comparison on the rest.
    reference_path = args.reference / family / sample / variant / "input.mp4"
    if not reference_path.is_file():
        reference_path = (
            args.reference / family / sample / "variants" / variant / "ground_truth.mp4"
        )
    stem = f"{family}.{sample}.{variant}"
    matches = sorted(args.generated.glob(f"{stem}/**/*.mp4"))
    if not reference_path.is_file():
        result.reasons.append(f"no reference render at {reference_path}")
        return result
    if not matches:
        result.reasons.append(f"no generated clip under {args.generated / stem}")
        return result

    reference, candidate = decode(reference_path), decode(matches[0])
    if not reference or not candidate:
        result.reasons.append("could not decode reference or candidate")
        return result
    if abs(len(candidate) - len(reference)) > FRAME_COUNT_TOLERANCE:
        # A clip that lost frames lost part of the outcome with them. The reference here
        # is the held-to-93 clip that was actually submitted, so a mismatch is real.
        result.reasons.append(f"{len(candidate)} frames generated against {len(reference)}")
        return result

    footprint = answer_footprint(reference)
    coverage = float(footprint.mean())
    result.metrics["answer_footprint_fraction"] = coverage
    if coverage == 0.0:
        result.reasons.append("reference has no moving content; footprint undefined")
        return result

    metrics, reasons = compare_footprints(reference, candidate, footprint)
    result.metrics.update(metrics)

    if mode == "verify":
        # Distributed answers cannot be repaired -- restoring them would mean pasting the
        # whole scene back, which is just discarding the generation.
        if reasons:
            result.reasons = reasons
            return result
        result.verdict = "ACCEPT"
        output = args.output / stem / "final.mp4"
        encode(candidate, output)
        result.output = str(output)
        return result

    # Restorable: the footprint is localised, so paste it back and re-verify. Position
    # failures still reject -- a restore fixes the answer's APPEARANCE, not a clip whose
    # geometry moved underneath it.
    restored = restore_region(reference, candidate, footprint)
    output = args.output / stem / "final.mp4"
    encode(restored, output)
    result.output = str(output)
    if reasons:
        result.reasons = reasons + ["answer region restored, but geometry moved"]
        return result
    result.verdict = "ACCEPT"
    result.reasons.append("answer region composited back from the reference")
    return result


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    manifest = json.loads(args.manifest.read_text())
    verdicts = [gate_clip(entry, args) for entry in manifest.get("clips", [])]

    accepted = [v for v in verdicts if v.verdict == "ACCEPT"]
    by_family: dict[str, dict[str, int]] = {}
    for verdict in verdicts:
        bucket = by_family.setdefault(verdict.family, {"accept": 0, "reject": 0})
        bucket["accept" if verdict.verdict == "ACCEPT" else "reject"] += 1

    report = {
        "verdicts": [v.to_dict() for v in verdicts],
        "by_family": by_family,
        "accepted": len(accepted),
        "total": len(verdicts),
        "thresholds": {
            "moving_pixel_delta": MOVING_PIXEL_DELTA,
            "max_centroid_shift_px": MAX_CENTROID_SHIFT_PIXELS,
            "max_footprint_iou_loss": MAX_FOOTPRINT_IOU_LOSS,
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2))
    logger.info("%d/%d accepted -> %s", len(accepted), len(verdicts), args.report)
    for verdict in verdicts:
        if verdict.verdict != "ACCEPT":
            logger.warning(
                "%s/%s/%s REJECT: %s",
                verdict.family,
                verdict.sample,
                verdict.variant,
                "; ".join(verdict.reasons),
            )
    for family, counts in sorted(by_family.items()):
        if counts["accept"] == 0 and counts["reject"]:
            logger.warning(
                "%s accepted 0 of %d -- evidence the route is wrong for this family, "
                "NOT a reason to loosen the gate",
                family,
                counts["reject"],
            )


if __name__ == "__main__":
    main()
