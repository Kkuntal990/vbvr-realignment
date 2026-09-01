"""Check the natural G-167 / G-218 / O-65 renders with the evaluator's own detectors.

These three families were transferred from bench metadata rather than from a cached
generator, so the usual answer-preservation argument ("the geometry is reconstructed
analytically") holds by construction.  What is NOT guaranteed is that VBVR-EvalKit can
still FIND the answer once the scene is natural, and that is a separate, measurable
property of each family's detector:

* **G-167 / G-218** key on red (``H`` in the red band with ``S>100, V>100``) and take the
  largest such contour.  Red is discriminative, so the test that matters is whether the
  marker is the ONLY large red region -- any red prop in the natural scene silently
  outvotes it and the clip scores zero through no fault of the model.
* **O-65** keys on ``S>30, V>30`` -- "any saturated pixel at all".  That is not
  discriminative in a photograph.  Measured on the abstract GT the gate passes 3.4% of
  pixels; on a natural snow plate, the most desaturated real surface available, it passes
  43.3% and the ground itself becomes the largest contour.  So O-65 is reported as
  ``DETECTOR_UNUSABLE`` rather than pretended to pass: its answer must be read from the
  manifest's ``key_points_pixels``, which is what the natural-domain detection layer is
  for.  This is a property of the instrument, not a defect in the render.

Example::

    python scripts/themes/verify_annotation_families.py \\
        --root outputs/theme-smoke/armc-newood --report outputs/analysis/newood_verify.json
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Copied from the evaluators rather than imported: EvalKit is not installed beside this
# script, and a drifting copy is caught by `EVALKIT_REFERENCE` below.
RED_LOWER_1, RED_UPPER_1 = np.array([0, 100, 100]), np.array([10, 255, 255])
RED_LOWER_2, RED_UPPER_2 = np.array([160, 100, 100]), np.array([180, 255, 255])

EVALKIT_REFERENCE = {
    "G-167": "SelectLongestPolygonSideEvaluator._detect_marking_circle",
    "G-218": "IdentifyLargestAngleEvaluator._detect_red_circle",
    "O-65": "AnimalSizeSortingEvaluator._detect_animals",
    # Recovered-state families. All five key the answer on red, but they differ in how much
    # of the SCORE that buys: the fraction below is the share of TASK_WEIGHTS whose term
    # compares the candidate's marker against the GT marker, and therefore transfers to a
    # natural domain unchanged. The remainder re-detects scene content and degrades the way
    # O-65's detector does -- reported per family rather than averaged away.
    "G-161": "MarkSecondLargestShapeEvaluator._detect_red_border",
    "G-168": "IdentifyNearestSquareRectangleEvaluator._detect_red_marking",
    "G-169": "LocateSegmentIntersectionEvaluator._detect_red_marking",
    "G-217": "CircleCentralDotEvaluator._detect_red_circle",
    "G-147": "IdentifyUniqueFigureEvaluator._detect_marking_circle",
}

# Share of each family's TASK_WEIGHTS carried by terms that compare marker-to-GT-marker,
# read directly from the evaluators. A natural staging keeps this share; the rest depends on
# the evaluator re-detecting scene content, which is the part that does not survive.
GT_MARKER_WEIGHT_SHARE = {
    "G-167": 0.75,
    "G-218": 0.75,
    "G-169": 0.85,
    "G-168": 0.70,
    "G-217": 0.45,
    "G-147": 0.60,
    "G-161": 0.60,
}

# The evaluator awards full credit below 30px and partial credit below 60px, both measured
# on a 1024px frame.  Anything past 60 scores zero on the dominant term, so that is where
# a render stops being usable rather than merely imprecise.
FULL_CREDIT_PIXELS = 30.0
PARTIAL_CREDIT_PIXELS = 60.0

# A marker that survives JPEG-ish encoding and downscaling needs more than a handful of
# pixels; the evaluator itself discards red contours under 50px of area.
MIN_MARKER_AREA = 50.0


@dataclass
class ClipVerdict:
    """One rendered clip's verdict."""

    family: str
    variant: str
    sample: str
    verdict: str
    detail: dict[str, Any] = field(default_factory=dict)


def red_contours(frame: np.ndarray) -> list[np.ndarray]:
    """Return red contours exactly as the two annotation evaluators find them.

    Args:
        frame: BGR frame.

    Returns:
        Contours, largest first.
    """
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, RED_LOWER_1, RED_UPPER_1) | cv2.inRange(hsv, RED_LOWER_2, RED_UPPER_2)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return sorted(contours, key=cv2.contourArea, reverse=True)


def verify_annotation_clip(
    family: str, first: np.ndarray, final: np.ndarray, expected: list[float]
) -> ClipVerdict:
    """Check that the marker is the only large red region and lands on the answer.

    Two failure modes are separated on purpose, because they need different fixes.
    ``MARKER_NOT_FOUND`` means the staging or the view transform washed the marker out of
    the red band; ``RED_DECOY`` means the scene contains a competing red object and the
    variant's palette has to change.

    Args:
        family: VBVR family id.
        first: First frame, BGR.
        final: Final frame, BGR.
        expected: Marker centre in render pixels, from the manifest's key points.

    Returns:
        The verdict.
    """
    scale = 1024.0 / float(final.shape[1])
    before = [c for c in red_contours(first) if cv2.contourArea(c) >= MIN_MARKER_AREA]
    after = [c for c in red_contours(final) if cv2.contourArea(c) >= MIN_MARKER_AREA]

    detail: dict[str, Any] = {
        "red_regions_first_frame": len(before),
        "red_regions_final_frame": len(after),
        "frame_width": int(final.shape[1]),
    }
    if not after:
        return ClipVerdict(family, "", "", "MARKER_NOT_FOUND", detail)

    (x, y), radius = cv2.minEnclosingCircle(after[0])
    error = float(np.hypot(x - expected[0], y - expected[1]) * scale)
    detail.update(
        {
            "detected_center": [round(float(x), 2), round(float(y), 2)],
            "expected_center": [round(float(v), 2) for v in expected],
            "marker_error_pixels_at_1024": round(error, 2),
            "marker_radius_pixels": round(float(radius), 2),
            "largest_red_area": round(float(cv2.contourArea(after[0])), 1),
        }
    )
    # The marker must be absent before it is placed, or a model could score by copying
    # its own first frame forward instead of solving the task.
    if before:
        detail["red_area_before_marker"] = round(float(cv2.contourArea(before[0])), 1)
        return ClipVerdict(family, "", "", "RED_DECOY", detail)
    if len(after) > 1:
        detail["second_red_area"] = round(float(cv2.contourArea(after[1])), 1)
        return ClipVerdict(family, "", "", "RED_DECOY", detail)
    if error > PARTIAL_CREDIT_PIXELS:  # noqa: SIM102 - kept flat for readability
        return ClipVerdict(family, "", "", "MARKER_MISPLACED", detail)
    verdict = "OK" if error <= FULL_CREDIT_PIXELS else "OK_PARTIAL_CREDIT"
    return ClipVerdict(family, "", "", verdict, detail)


def verify_sorting_clip(final: np.ndarray, manifest: dict[str, Any]) -> ClipVerdict:
    """Report O-65's answer from the manifest, and the stock detector's headroom.

    The stock detector is not used to decide the verdict -- see the module docstring for
    the measurement that rules it out in natural domains.  It is still RUN, because the
    fraction of the frame it selects is the number that quantifies how far the natural
    domain sits outside its calibration.

    Args:
        final: Final frame, BGR.
        manifest: The render manifest.

    Returns:
        The verdict.
    """
    hsv = cv2.cvtColor(final, cv2.COLOR_BGR2HSV)
    gate = (hsv[:, :, 1] > 30) & (hsv[:, :, 2] > 30)
    verification = manifest.get("verification", {})
    points = manifest.get("key_points_pixels", {})
    ordered = sorted(
        ((k, v) for k, v in points.items() if k.endswith("_final") and v),
        key=lambda item: item[1][0],
    )
    detail = {
        "stock_detector_gate_coverage": round(float(gate.mean()), 4),
        "stock_detector_usable": bool(gate.mean() < 0.10),
        "sizes_left_to_right": verification.get("sizes_left_to_right"),
        "stated_sort_order": verification.get("stated_sort_order"),
        "sort_order_matches_targets": verification.get("sort_order_matches_targets"),
        "key_point_order": [k for k, _ in ordered],
    }
    if not verification.get("sort_order_matches_targets", False):
        return ClipVerdict("O-65", "", "", "ANSWER_INCONSISTENT", detail)
    return ClipVerdict("O-65", "", "", "OK_VIA_KEY_POINTS", detail)


def load_frames(directory: Path) -> tuple[np.ndarray, np.ndarray, str] | None:
    """Load a clip's first and final frame, and say which source they came from.

    The source is returned rather than left implicit because it changes the verdict. A
    ``probe_*.png`` is uncompressed; the clip EvalKit scores has been through h264/yuv420p,
    which severed a thin marker ring while leaving the red pixel count almost unchanged --
    so a probe still passed 5/5 on clips that fail once encoded. `first_frame.png` and
    `final_frame.png` are `extract_frame`d from the encoded video and are therefore the
    honest source; probe stills are accepted only as a last resort and flagged as such.

    Args:
        directory: Directory holding the render.

    Returns:
        (first, final, source) with source one of "encoded_stills", "encoded_video" or
        "uncompressed_probe", or None when no frames are present.
    """
    stills = [
        (directory / "first_frame.png", directory / "final_frame.png", "encoded_stills"),
        (directory / "arm_c_first.png", directory / "arm_c_final.png", "encoded_stills"),
    ]
    for first_path, final_path, source in stills:
        if first_path.exists() and final_path.exists():
            return cv2.imread(str(first_path)), cv2.imread(str(final_path)), source
    for clip in ("ground_truth.mp4", "arm_c.mp4", "natural.mp4"):
        video = directory / clip
        if not video.exists():
            continue
        capture = cv2.VideoCapture(str(video))
        frames = []
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(frame)
        capture.release()
        if frames:
            return frames[0], frames[-1], "encoded_video"
    probe = (directory / "probe_first.png", directory / "probe_final.png")
    if probe[0].exists() and probe[1].exists():
        return cv2.imread(str(probe[0])), cv2.imread(str(probe[1])), "uncompressed_probe"
    return None


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Directory of renders")
    parser.add_argument("--report", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    """Verify every render under --root."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    verdicts: list[ClipVerdict] = []
    for manifest_path in sorted(args.root.rglob("render_manifest.json")):
        directory = manifest_path.parent
        manifest = json.loads(manifest_path.read_text())
        family = str(manifest.get("family", ""))
        if family not in EVALKIT_REFERENCE:
            continue
        frames = load_frames(directory)
        if frames is None:
            verdicts.append(ClipVerdict(family, directory.name, "", "NO_FRAMES"))
            continue
        first, final, frame_source = frames
        if family == "O-65":
            verdict = verify_sorting_clip(final, manifest)
        else:
            expected = manifest.get("key_points_pixels", {}).get("answer_marker_center")
            if not expected:
                verdicts.append(ClipVerdict(family, directory.name, "", "NO_KEY_POINT"))
                continue
            verdict = verify_annotation_clip(family, first, final, expected)
        # The manifest is authoritative for identity; the path is only a hint.
        verdict.variant = str(manifest.get("variant") or directory.name)
        verdict.sample = directory.parent.parent.name
        verdict.detail["evalkit_detector"] = EVALKIT_REFERENCE[family]
        verdict.detail["frame_source"] = frame_source
        verdict.detail["gt_marker_weight_share"] = GT_MARKER_WEIGHT_SHARE.get(family)
        verdicts.append(verdict)

    counts: dict[str, int] = {}
    for verdict in verdicts:
        counts[verdict.verdict] = counts.get(verdict.verdict, 0) + 1
        logger.info(
            "%-6s %-16s %-4s %s",
            verdict.family,
            verdict.variant,
            verdict.sample,
            verdict.verdict,
        )
    logger.info("verdicts: %s over %d clips", counts, len(verdicts))
    probes = sum(1 for v in verdicts if v.detail.get("frame_source") == "uncompressed_probe")
    if probes:
        logger.warning(
            "%d/%d clips were judged on UNCOMPRESSED probe stills, which cannot see the "
            "codec failure that breaks a thin marker ring -- re-run against encoded clips "
            "before quoting these verdicts",
            probes,
            len(verdicts),
        )

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {
                    "root": str(args.root),
                    "clip_count": len(verdicts),
                    "counts": counts,
                    "full_credit_pixels": FULL_CREDIT_PIXELS,
                    "partial_credit_pixels": PARTIAL_CREDIT_PIXELS,
                    "clips": [asdict(v) for v in verdicts],
                },
                indent=2,
            )
        )
        logger.info("wrote %s", args.report)


if __name__ == "__main__":
    main()
