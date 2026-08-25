#!/usr/bin/env python3
"""Gate a natural-domain video against its matched abstract VBVR twin.

This is a *construction* gate, not an EvalKit replacement.  Its question is narrower:
did the naturalization stage change anything other than visual domain?

The gate deliberately fails closed.  It can currently certify rigid single-object
translation for O-15, O-32, and O-62.  Other families still receive technical,
first-frame, and unexpected-background checks, but their task-specific state is reported
as ``UNMEASURABLE`` until a family adapter exists.  An unmeasured clip is never accepted.

Inputs are the files already packaged by ``prepare_vace_a14b_50.py``:

* ``control_padded.mp4`` -- the abstract ground-truth motion at 16 fps;
* ``reference.png`` -- the proposed natural first frame;
* ``vace_a14b.mp4`` -- the naturalized candidate;
* ``smoke_spec.json`` -- hashes and the temporal/render contract.

The measurements follow three literature-backed ideas:

* VIPE samples multiple image edits and filters for faithfulness to the original task.
  Here, initial target position is checked from pixels rather than delegated to a VLM.
* ControlNet++ cycle consistency re-extracts a condition from the generated output and
  compares it with the input condition.  Here, motion, position, and colour are
  re-extracted from the candidate and compared with the abstract control.
* VIPE's RushHour parser rejects object morphing below NCC 0.6 and structural background
  changes above 1,000 connected pixels.  We use the same 1,000-pixel structural sentinel,
  supplemented with temporal MAD and CIELAB identity checks.

Example:
    python scripts/themes/gate_natural_transfer.py \
        --root outputs/natural-vace-50/batch \
        --report outputs/natural-vace-50/batch/quality_gate.json
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

import cv2
import numpy as np

PASS = "PASS"
FAIL = "FAIL"
UNMEASURABLE = "UNMEASURABLE"

# These are screening bars, not claims about human perception.  Every bar is exposed in
# the JSON report and exercised by a known-good/known-bad corruption test.
FIRST_FRAME_SSIM_MIN = 0.70
FIRST_FRAME_EDGE_F1_MIN = 0.50
MOTION_PIXEL_DELTA = 12.0
MOTION_TUBE_DILATE_FRAC = 0.02
MAX_MOTION_TUBE_FRACTION = 0.60
BACKGROUND_MAD_MAX = 3.0
BACKGROUND_PIXEL_DELTA = 25.0
BACKGROUND_COMPONENT_MAX_PIXELS = 1000
TARGET_LAYOUT_TOLERANCE_FRAC = 1.0 / 30.0
TARGET_ENDPOINT_TOLERANCE_FRAC = 1.0 / 15.0
TARGET_PATH_TOLERANCE_FRAC = 2.0 / 15.0
TARGET_MIN_COVERAGE = 0.90
TARGET_SEARCH_RADIUS_FRAC = 0.045
TARGET_MATCH_DELTA_E = 35.0
TARGET_COLOUR_P95_MAX_DELTA_E = 25.0
DEFAULT_SAMPLES = 16


@dataclass(frozen=True)
class FamilyProfile:
    """Which invariants can be extracted reliably for one family."""

    static_camera: bool
    target_kind: str | None = None
    semantic_note: str = "family-specific state adapter not implemented"


FAMILY_PROFILES: dict[str, FamilyProfile] = {
    "O-15": FamilyProfile(True, "dark_compact", "rigid bouncing object"),
    "O-18": FamilyProfile(True, None, "requires a refraction-angle adapter"),
    "O-39": FamilyProfile(True, None, "requires maze topology and route adapters"),
    "O-45": FamilyProfile(True, None, "requires sequence-token identity and colour adapter"),
    "O-55": FamilyProfile(False, None, "requires rigid-3D/camera-pose adapter"),
    "O-24": FamilyProfile(True, None, "requires domino count, pose, and timing adapter"),
    "G-21": FamilyProfile(True, None, "requires occluder and visibility-order adapter"),
    "O-16": FamilyProfile(True, None, "requires additive-colour region adapter"),
    "O-32": FamilyProfile(True, "red_compact", "rigid rolling object"),
    "O-62": FamilyProfile(True, "red_compact", "rigid vertical object"),
}


@dataclass
class TargetObservation:
    """One connected target component in a frame."""

    mask: np.ndarray
    centroid: np.ndarray
    area: int


@dataclass
class ControlAnalysis:
    """Reusable facts extracted once from a family's abstract control."""

    tube: np.ndarray
    tube_fraction: float
    targets: list[TargetObservation | None]
    frame_count: int


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of ``path``."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_video(path: Path) -> np.ndarray:
    """Decode an MP4 to ``(T,H,W,3)`` BGR uint8 frames."""
    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise RuntimeError(f"decoded no frames from {path}")
    return np.stack(frames)


def probe_video(path: Path) -> dict[str, str]:
    """Return browser/render contract fields from ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_read_frames",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)["streams"][0]


def global_ssim(left: np.ndarray, right: np.ndarray) -> float:
    """Compute standard single-scale SSIM over two BGR frames."""
    a = cv2.cvtColor(left, cv2.COLOR_BGR2GRAY).astype(np.float32)
    b = cv2.cvtColor(right, cv2.COLOR_BGR2GRAY).astype(np.float32)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_a = cv2.GaussianBlur(a, (11, 11), 1.5)
    mu_b = cv2.GaussianBlur(b, (11, 11), 1.5)
    var_a = cv2.GaussianBlur(a * a, (11, 11), 1.5) - mu_a * mu_a
    var_b = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mu_b * mu_b
    covariance = cv2.GaussianBlur(a * b, (11, 11), 1.5) - mu_a * mu_b
    score = ((2 * mu_a * mu_b + c1) * (2 * covariance + c2)) / (
        (mu_a * mu_a + mu_b * mu_b + c1) * (var_a + var_b + c2)
    )
    return float(score.mean())


def edge_f1(left: np.ndarray, right: np.ndarray) -> float:
    """Return a one-pixel-tolerant symmetric Canny-edge F1 score."""
    left_edges = cv2.Canny(cv2.cvtColor(left, cv2.COLOR_BGR2GRAY), 80, 160) > 0
    right_edges = cv2.Canny(cv2.cvtColor(right, cv2.COLOR_BGR2GRAY), 80, 160) > 0
    if not left_edges.any() and not right_edges.any():
        return 1.0
    kernel = np.ones((3, 3), dtype=np.uint8)
    left_dilated = cv2.dilate(left_edges.astype(np.uint8), kernel).astype(bool)
    right_dilated = cv2.dilate(right_edges.astype(np.uint8), kernel).astype(bool)
    precision = float((left_edges & right_dilated).sum()) / max(1, int(left_edges.sum()))
    recall = float((right_edges & left_dilated).sum()) / max(1, int(right_edges.sum()))
    return 2.0 * precision * recall / max(1e-12, precision + recall)


def sample_indices(length: int, count: int = DEFAULT_SAMPLES) -> np.ndarray:
    """Return deterministic, evenly spaced unique indices."""
    return np.unique(np.linspace(0, length - 1, min(length, count)).round().astype(int))


def expected_motion_tube(
    control: np.ndarray,
    pixel_delta: float = MOTION_PIXEL_DELTA,
    dilate_frac: float = MOTION_TUBE_DILATE_FRAC,
) -> np.ndarray:
    """Return every pixel the abstract task permits to change, with a small margin."""
    median = np.median(control.astype(np.float32), axis=0)
    deviation = np.max(np.abs(control.astype(np.float32) - median), axis=3)
    tube = (deviation.max(axis=0) > pixel_delta).astype(np.uint8)
    radius = max(1, int(round(dilate_frac * min(control.shape[1:3]))))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    return cv2.dilate(tube, kernel).astype(bool)


def _largest_component(mask: np.ndarray) -> int:
    """Return the largest foreground connected-component area."""
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    if count <= 1:
        return 0
    return int(stats[1:, cv2.CC_STAT_AREA].max())


def measure_background(candidate: np.ndarray, tube: np.ndarray) -> dict[str, Any]:
    """Measure temporal changes where the abstract control says nothing may move."""
    outside = ~tube
    if not outside.any() or float(tube.mean()) > MAX_MOTION_TUBE_FRACTION:
        return {
            "status": UNMEASURABLE,
            "tube_fraction": round(float(tube.mean()), 5),
            "reason": "the allowed-motion tube leaves too little static area",
        }

    frames = candidate[sample_indices(len(candidate))].astype(np.float32)
    temporal_median = np.median(frames, axis=0)
    median_blur = cv2.GaussianBlur(temporal_median, (5, 5), 0)
    corrected: list[np.ndarray] = []
    largest_components: list[int] = []
    for frame in frames:
        # Remove only a global RGB exposure offset.  Geometry/camera shifts remain visible
        # and are supposed to fail: the task requests domain transfer, not camera editing.
        offset = np.median((frame - temporal_median)[outside], axis=0)
        adjusted = np.clip(frame - offset, 0, 255)
        corrected.append(adjusted)
        blurred = cv2.GaussianBlur(adjusted, (5, 5), 0)
        delta = np.max(np.abs(blurred - median_blur), axis=2)
        changed = ((delta > BACKGROUND_PIXEL_DELTA) & outside).astype(np.uint8)
        changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        largest_components.append(_largest_component(changed))

    corrected_array = np.stack(corrected)
    mad = float(np.abs(corrected_array - temporal_median)[:, outside, :].mean())
    max_component = max(largest_components, default=0)
    passed = mad <= BACKGROUND_MAD_MAX and max_component <= BACKGROUND_COMPONENT_MAX_PIXELS
    reasons = []
    if mad > BACKGROUND_MAD_MAX:
        reasons.append(f"temporal MAD {mad:.2f} exceeds {BACKGROUND_MAD_MAX:.2f}")
    if max_component > BACKGROUND_COMPONENT_MAX_PIXELS:
        reasons.append(
            f"unexpected connected change {max_component}px exceeds "
            f"{BACKGROUND_COMPONENT_MAX_PIXELS}px"
        )
    return {
        "status": PASS if passed else FAIL,
        "tube_fraction": round(float(tube.mean()), 5),
        "sampled_frames": len(frames),
        "temporal_mad": round(mad, 4),
        "max_unexpected_component_pixels": max_component,
        "frames_over_component_bar": sum(
            area > BACKGROUND_COMPONENT_MAX_PIXELS for area in largest_components
        ),
        "reason": "; ".join(reasons),
    }


def _candidate_target_mask(frame: np.ndarray, target_kind: str) -> np.ndarray:
    """Build a high-recall colour mask for a task-critical abstract target."""
    if target_kind == "red_compact":
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        return (
            ((hsv[..., 0] < 12) | (hsv[..., 0] > 170))
            & (hsv[..., 1] > 100)
            & (hsv[..., 2] > 70)
        )
    if target_kind == "dark_compact":
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) < 80
    raise ValueError(f"unknown target kind {target_kind!r}")


def find_target(
    frame: np.ndarray,
    target_kind: str,
    expected_xy: Sequence[float] | None = None,
    previous_xy: Sequence[float] | None = None,
) -> TargetObservation | None:
    """Resolve a compact target component, preferring expected/previous position."""
    mask = _candidate_target_mask(frame, target_kind).astype(np.uint8)
    margin = max(4, int(round(min(mask.shape) * 0.02)))
    mask[:margin] = 0
    mask[-margin:] = 0
    mask[:, :margin] = 0
    mask[:, -margin:] = 0
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)
    choices: list[tuple[float, int, int]] = []
    anchor = expected_xy if expected_xy is not None else previous_xy
    for index in range(1, count):
        _, _, width, height, area = (int(value) for value in stats[index])
        aspect = max(width, height) / max(1, min(width, height))
        if not (12 <= area <= 5000 and aspect <= 3.0):
            continue
        distance = 0.0
        if anchor is not None:
            distance = float(np.linalg.norm(centroids[index] - np.asarray(anchor)))
        # Distance dominates when an anchor exists; otherwise prefer the largest compact
        # blob (the abstract controls have exactly one target of the requested colour).
        choices.append((distance, -area, index))
    if not choices:
        return None
    chosen = min(choices)[2]
    component = labels == chosen
    return TargetObservation(component, centroids[chosen].astype(float), int(component.sum()))


def analyze_control(control: np.ndarray, profile: FamilyProfile) -> ControlAnalysis:
    """Extract the allowed-change tube and optional task target from an abstract clip."""
    tube = expected_motion_tube(control)
    targets: list[TargetObservation | None] = []
    previous: np.ndarray | None = None
    if profile.target_kind is not None:
        for frame in control:
            target = find_target(frame, profile.target_kind, previous_xy=previous)
            targets.append(target)
            if target is not None:
                previous = target.centroid
    else:
        targets = [None] * len(control)
    return ControlAnalysis(tube, float(tube.mean()), targets, len(control))


def _lab_descriptor(frame: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Return the median OpenCV-CIELAB descriptor under ``mask``."""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)
    return np.median(lab[mask], axis=0)


def _target_from_descriptor(
    frame: np.ndarray,
    expected_xy: Sequence[float],
    descriptor: np.ndarray,
    reference_area: int,
) -> tuple[TargetObservation | None, float | None]:
    """Find a natural target near its controlled position by CIELAB appearance."""
    height, width = frame.shape[:2]
    radius = max(12, int(round(TARGET_SEARCH_RADIUS_FRAC * math.hypot(width, height))))
    x, y = (int(round(float(value))) for value in expected_xy)
    left, right = max(0, x - radius), min(width, x + radius + 1)
    top, bottom = max(0, y - radius), min(height, y + radius + 1)
    if left >= right or top >= bottom:
        return None, None
    roi = frame[top:bottom, left:right]
    lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    distance = np.linalg.norm(lab - descriptor.reshape(1, 1, 3), axis=2)
    mask = (distance <= TARGET_MATCH_DELTA_E).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)
    choices: list[tuple[float, float, int]] = []
    min_area = max(8, int(round(reference_area * 0.10)))
    max_area = max(min_area, int(round(reference_area * 6.0)))
    for index in range(1, count):
        area = int(stats[index, cv2.CC_STAT_AREA])
        if not min_area <= area <= max_area:
            continue
        global_centroid = centroids[index] + np.array([left, top], dtype=float)
        spatial_error = float(np.linalg.norm(global_centroid - np.asarray(expected_xy)))
        median_delta = float(np.median(distance[labels == index]))
        choices.append((spatial_error, median_delta, index))
    if not choices:
        return None, None
    chosen = min(choices)[2]
    local_mask = labels == chosen
    full_mask = np.zeros((height, width), dtype=bool)
    full_mask[top:bottom, left:right] = local_mask
    centroid = centroids[chosen] + np.array([left, top], dtype=float)
    observed_descriptor = _lab_descriptor(frame, full_mask)
    delta_e = float(np.linalg.norm(observed_descriptor - descriptor))
    return TargetObservation(full_mask, centroid, int(full_mask.sum())), delta_e


def measure_rigid_target(
    candidate: np.ndarray,
    reference: np.ndarray,
    analysis: ControlAnalysis,
    profile: FamilyProfile,
) -> dict[str, Any]:
    """Check initial layout, path, endpoint, presence, and colour for a rigid target."""
    assert profile.target_kind is not None
    valid = [index for index, target in enumerate(analysis.targets) if target is not None]
    if not valid:
        return {"status": UNMEASURABLE, "reason": "target absent from abstract control"}
    first_index = valid[0]
    source_first = analysis.targets[first_index]
    assert source_first is not None
    natural_first = find_target(
        reference,
        profile.target_kind,
        expected_xy=source_first.centroid,
    )
    if natural_first is None:
        return {
            "status": FAIL,
            "stage": "reference_layout",
            "reason": "task target not found in the natural reference image",
        }

    diagonal = math.hypot(reference.shape[1], reference.shape[0])
    layout_error = float(np.linalg.norm(natural_first.centroid - source_first.centroid)) / diagonal
    if layout_error > TARGET_LAYOUT_TOLERANCE_FRAC:
        return {
            "status": FAIL,
            "stage": "reference_layout",
            "layout_error_fraction_of_diagonal": round(layout_error, 5),
            "source_centroid": source_first.centroid.round(2).tolist(),
            "natural_centroid": natural_first.centroid.round(2).tolist(),
            "reason": (
                f"natural first-frame target moved by {layout_error:.4f} of the diagonal; "
                f"bar is {TARGET_LAYOUT_TOLERANCE_FRAC:.4f}"
            ),
        }

    descriptor = _lab_descriptor(reference, natural_first.mask)
    chosen_indices = [index for index in sample_indices(len(analysis.targets)) if index in valid]
    detections: list[tuple[int, TargetObservation, float]] = []
    for index in chosen_indices:
        if index >= len(candidate):
            continue
        expected = analysis.targets[index]
        assert expected is not None
        target, delta_e = _target_from_descriptor(
            candidate[index], expected.centroid, descriptor, natural_first.area
        )
        if target is not None and delta_e is not None:
            detections.append((index, target, delta_e))

    coverage = len(detections) / max(1, len(chosen_indices))
    if not detections:
        return {
            "status": FAIL,
            "stage": "candidate_target",
            "layout_error_fraction_of_diagonal": round(layout_error, 5),
            "coverage": 0.0,
            "reason": "natural target could not be re-detected in any sampled frame",
        }

    errors = []
    colours = []
    for index, target, delta_e in detections:
        expected = analysis.targets[index]
        assert expected is not None
        errors.append(float(np.linalg.norm(target.centroid - expected.centroid)) / diagonal)
        colours.append(delta_e)
    endpoint_error = errors[-1]
    max_path_error = max(errors)
    colour_p95 = float(np.percentile(colours, 95))
    passed = (
        coverage >= TARGET_MIN_COVERAGE
        and endpoint_error <= TARGET_ENDPOINT_TOLERANCE_FRAC
        and max_path_error <= TARGET_PATH_TOLERANCE_FRAC
        and colour_p95 <= TARGET_COLOUR_P95_MAX_DELTA_E
    )
    reasons = []
    if coverage < TARGET_MIN_COVERAGE:
        reasons.append(f"target coverage {coverage:.2f} below {TARGET_MIN_COVERAGE:.2f}")
    if endpoint_error > TARGET_ENDPOINT_TOLERANCE_FRAC:
        reasons.append("controlled endpoint not preserved")
    if max_path_error > TARGET_PATH_TOLERANCE_FRAC:
        reasons.append("controlled path not preserved")
    if colour_p95 > TARGET_COLOUR_P95_MAX_DELTA_E:
        reasons.append("target colour/identity changed over time")
    return {
        "status": PASS if passed else FAIL,
        "stage": "candidate_target",
        "layout_error_fraction_of_diagonal": round(layout_error, 5),
        "sampled_frames": len(chosen_indices),
        "detected_frames": len(detections),
        "coverage": round(coverage, 4),
        "endpoint_error_fraction_of_diagonal": round(endpoint_error, 5),
        "max_path_error_fraction_of_diagonal": round(max_path_error, 5),
        "colour_p95_delta_e": round(colour_p95, 3),
        "reason": "; ".join(reasons),
    }


def contract_gate(directory: Path, spec: dict[str, Any]) -> dict[str, Any]:
    """Validate file provenance and the exact browser/temporal contract."""
    candidate = directory / "vace_a14b.mp4"
    control = directory / "control_padded.mp4"
    reference = directory / "reference.png"
    missing = [path.name for path in (candidate, control, reference) if not path.is_file()]
    if missing:
        return {"status": FAIL, "reason": f"missing files: {', '.join(missing)}"}
    stream = probe_video(candidate)
    expected = {
        "codec_name": "h264",
        "width": "512",
        "height": "512",
        "pix_fmt": "yuv420p",
        "avg_frame_rate": "16/1",
        "nb_read_frames": str(spec["native_frames"]),
    }
    # ffprobe represents numeric values as JSON numbers on some versions.
    actual = {key: str(stream.get(key)) for key in expected}
    mismatches = {
        key: {"expected": value, "actual": actual[key]}
        for key, value in expected.items()
        if actual[key] != value
    }
    provenance = {
        "control": sha256(control) == spec["control_sha256"],
        "reference": sha256(reference) == spec["reference_sha256"],
    }
    passed = not mismatches and all(provenance.values())
    return {
        "status": PASS if passed else FAIL,
        "stream": stream,
        "mismatches": mismatches,
        "provenance": provenance,
        "reason": "" if passed else "render contract or matched-input hash changed",
    }


def anchor_gate(candidate_first: np.ndarray, reference: np.ndarray) -> dict[str, Any]:
    """Check that VACE did not redraw the accepted natural first frame beyond recognition."""
    ssim = global_ssim(candidate_first, reference)
    edges = edge_f1(candidate_first, reference)
    passed = ssim >= FIRST_FRAME_SSIM_MIN or edges >= FIRST_FRAME_EDGE_F1_MIN
    return {
        "status": PASS if passed else FAIL,
        "ssim": round(ssim, 5),
        "edge_f1": round(edges, 5),
        "rule": "SSIM or edge-F1 must pass",
        "reason": "" if passed else "generated first frame no longer matches its natural reference",
    }


def combine_statuses(gates: Iterable[dict[str, Any]]) -> str:
    """Return REJECT, REVIEW, or ACCEPT without converting unknowns into passes."""
    statuses = [gate["status"] for gate in gates]
    if FAIL in statuses:
        return "REJECT"
    if UNMEASURABLE in statuses:
        return "REVIEW"
    return "ACCEPT"


def gate_item(directory: Path, spec: dict[str, Any]) -> dict[str, Any]:
    """Run every applicable gate for one natural-domain candidate."""
    family = str(spec["family"])
    profile = FAMILY_PROFILES.get(
        family, FamilyProfile(True, None, "family has no quality-gate profile")
    )
    contract = contract_gate(directory, spec)
    if contract["status"] == FAIL:
        semantic = {"status": UNMEASURABLE, "reason": "contract failed; pixels not read"}
        return {
            "family": family,
            "variant_id": spec["variant_id"],
            "verdict": "REJECT",
            "gates": {"contract": contract, "semantic": semantic},
        }

    candidate = read_video(directory / "vace_a14b.mp4")
    control = read_video(directory / "control_padded.mp4")[: len(candidate)]
    if control.shape[1:3] != candidate.shape[1:3]:
        control = np.stack(
            [
                cv2.resize(frame, (candidate.shape[2], candidate.shape[1]), cv2.INTER_AREA)
                for frame in control
            ]
        )
    reference = cv2.imread(str(directory / "reference.png"), cv2.IMREAD_COLOR)
    if reference is None:
        raise RuntimeError(f"failed to read {directory / 'reference.png'}")
    reference = cv2.resize(
        reference, (candidate.shape[2], candidate.shape[1]), interpolation=cv2.INTER_AREA
    )
    analysis = analyze_control(control, profile)
    anchor = anchor_gate(candidate[0], reference)
    if profile.static_camera:
        background = measure_background(candidate, analysis.tube)
    else:
        background = {
            "status": UNMEASURABLE,
            "reason": "global camera motion is task-required for this family",
        }
    if profile.target_kind is not None:
        semantic = measure_rigid_target(candidate, reference, analysis, profile)
    else:
        semantic = {"status": UNMEASURABLE, "reason": profile.semantic_note}
    gates = {
        "contract": contract,
        "first_frame_anchor": anchor,
        "unexpected_background": background,
        "semantic_state": semantic,
    }
    return {
        "family": family,
        "variant_id": spec["variant_id"],
        "verdict": combine_statuses(gates.values()),
        "gates": gates,
    }


def thresholds() -> dict[str, Any]:
    """Expose all decision bars in the report for reproducibility."""
    return {
        "first_frame_ssim_min": FIRST_FRAME_SSIM_MIN,
        "first_frame_edge_f1_min": FIRST_FRAME_EDGE_F1_MIN,
        "motion_pixel_delta": MOTION_PIXEL_DELTA,
        "motion_tube_dilate_frac": MOTION_TUBE_DILATE_FRAC,
        "max_motion_tube_fraction": MAX_MOTION_TUBE_FRACTION,
        "background_mad_max": BACKGROUND_MAD_MAX,
        "background_pixel_delta": BACKGROUND_PIXEL_DELTA,
        "background_component_max_pixels": BACKGROUND_COMPONENT_MAX_PIXELS,
        "target_layout_tolerance_frac": TARGET_LAYOUT_TOLERANCE_FRAC,
        "target_endpoint_tolerance_frac": TARGET_ENDPOINT_TOLERANCE_FRAC,
        "target_path_tolerance_frac": TARGET_PATH_TOLERANCE_FRAC,
        "target_min_coverage": TARGET_MIN_COVERAGE,
        "target_match_delta_e": TARGET_MATCH_DELTA_E,
        "target_colour_p95_max_delta_e": TARGET_COLOUR_P95_MAX_DELTA_E,
    }


def run(root: Path, limit: int = 0) -> dict[str, Any]:
    """Gate the manifest-defined batch and return its complete report."""
    manifest = json.loads((root / "smoke_manifest.json").read_text())
    items = manifest["items"][: limit or None]
    results = []
    for index, spec in enumerate(items, start=1):
        directory = root / spec["family"] / "00" / "variants" / spec["variant_id"]
        try:
            result = gate_item(directory, spec)
        except Exception as exc:  # One damaged clip must not hide the other 49 readings.
            result = {
                "family": spec["family"],
                "variant_id": spec["variant_id"],
                "verdict": "REJECT",
                "gates": {"runtime": {"status": FAIL, "reason": str(exc)}},
            }
        results.append(result)
        print(
            f"[{index:02d}/{len(items):02d}] {result['family']}/{result['variant_id']}: "
            f"{result['verdict']}",
            flush=True,
        )
    counts = {
        name: sum(item["verdict"] == name for item in results)
        for name in ("ACCEPT", "REVIEW", "REJECT")
    }
    gate_failures: dict[str, int] = {}
    gate_unmeasurable: dict[str, int] = {}
    for item in results:
        for name, gate in item["gates"].items():
            if gate["status"] == FAIL:
                gate_failures[name] = gate_failures.get(name, 0) + 1
            elif gate["status"] == UNMEASURABLE:
                gate_unmeasurable[name] = gate_unmeasurable.get(name, 0) + 1
    return {
        "schema_version": 1,
        "purpose": "construction fidelity: natural domain transfer and nothing else",
        "acceptance_rule": (
            "ACCEPT only when every applicable gate passes; any failure rejects; any "
            "unmeasured invariant requires review and cannot enter the benchmark"
        ),
        "threshold_status": "provisional until the corruption battery is frozen",
        "thresholds": thresholds(),
        "summary": {
            "items": len(results),
            "verdicts": counts,
            "gate_failures": gate_failures,
            "gate_unmeasurable": gate_unmeasurable,
        },
        "items": results,
    }


def write_html_report(report: dict[str, Any], destination: Path) -> None:
    """Write a self-contained audit page beside the batch media."""
    cards = []
    for item in report["items"]:
        family = html.escape(item["family"])
        variant = html.escape(item["variant_id"])
        verdict = html.escape(item["verdict"])
        relative = f"{family}/00/variants/{variant}"
        rows = []
        for name, gate in item["gates"].items():
            status = html.escape(str(gate["status"]))
            reason = html.escape(str(gate.get("reason", "")))
            metrics = {
                key: value
                for key, value in gate.items()
                if key not in {"status", "reason", "stream", "mismatches", "provenance"}
            }
            rows.append(
                "<tr>"
                f"<th>{html.escape(name)}</th>"
                f"<td><span class='pill {status.lower()}'>{status}</span></td>"
                f"<td>{reason}</td>"
                f"<td><code>{html.escape(json.dumps(metrics, sort_keys=True))}</code></td>"
                "</tr>"
            )
        details = html.escape(json.dumps(item, indent=2))
        cards.append(
            f"""
            <article class="card {verdict.lower()}">
              <header><h2>{family} · {variant}</h2><strong>{verdict}</strong></header>
              <div class="media">
                <figure><figcaption>Abstract control</figcaption>
                  <video controls muted loop preload="metadata"
                    src="{relative}/control_padded.mp4"></video>
                </figure>
                <figure><figcaption>Natural first-frame target</figcaption>
                  <img loading="lazy" src="{relative}/reference.png" alt="Natural reference">
                </figure>
                <figure><figcaption>VACE candidate</figcaption>
                  <video controls muted loop preload="metadata"
                    src="{relative}/vace_a14b.mp4"></video>
                </figure>
              </div>
              <table><thead><tr><th>Gate</th><th>Status</th><th>Reason</th><th>Metrics</th></tr></thead>
                <tbody>{''.join(rows)}</tbody></table>
              <details><summary>Raw JSON</summary><pre>{details}</pre></details>
            </article>
            """
        )
    summary = report["summary"]
    css = """
      :root { color-scheme: dark; font: 15px/1.45 system-ui, sans-serif; }
      body { margin: 0 auto; max-width: 1500px; padding: 24px;
             background: #111318; color: #e8eaf0; }
      h1, h2, p { margin: 0; } .lede { margin: 8px 0 24px; color: #b8bdca; }
      .summary { display: flex; gap: 10px; margin: 16px 0 28px; flex-wrap: wrap; }
      .summary span, .pill { border-radius: 999px; padding: 4px 10px; background: #292d37; }
      .card { border: 2px solid #343a46; border-radius: 12px; padding: 16px; margin: 0 0 24px; }
      .card.accept { border-color: #2b9c67; } .card.review { border-color: #d69b2d; }
      .card.reject { border-color: #bf4c55; }
      header { display: flex; justify-content: space-between; }
      .media { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
               gap: 12px; margin: 14px 0; }
      figure { margin: 0; } figcaption { color: #b8bdca; margin-bottom: 5px; }
      video, img { width: 100%; aspect-ratio: 1; object-fit: contain;
                   background: #08090c; border-radius: 6px; }
      table { border-collapse: collapse; width: 100%; }
      th, td { border-top: 1px solid #343a46; padding: 7px; text-align: left;
               vertical-align: top; }
      td code { font-size: 12px; overflow-wrap: anywhere; } .pass { background: #195c3f; }
      .fail { background: #742f36; } .unmeasurable { background: #755418; }
      details { margin-top: 10px; } pre { overflow-x: auto; background: #090a0d; padding: 10px; }
      @media (max-width: 900px) { .media { grid-template-columns: 1fr; } }
    """
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Natural transfer gate</title>
      <style>{css}</style></head><body><h1>Natural-domain transfer quality gate</h1>
      <p class="lede">The abstract twin defines allowed task motion. ACCEPT requires every
      implemented fidelity check to pass; REVIEW means a semantic adapter is missing;
      any measured failure is REJECT.</p><div class="summary">
      <span>{summary['items']} clips</span><span>{summary['verdicts']['ACCEPT']} accept</span>
      <span>{summary['verdicts']['REVIEW']} review</span>
      <span>{summary['verdicts']['REJECT']} reject</span></div>{''.join(cards)}</body></html>"""
    destination.write_text(document)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path("outputs/natural-vace-50/batch")
    )
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--html-report", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    """Run the gate and write a JSON report."""
    args = parse_args()
    report = run(args.root, args.limit)
    destination = args.report or args.root / "quality_gate.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n")
    html_destination = args.html_report or args.root / "quality_gate.html"
    html_destination.parent.mkdir(parents=True, exist_ok=True)
    write_html_report(report, html_destination)
    print(json.dumps(report["summary"], indent=2))
    print(f"wrote {destination}")
    print(f"wrote {html_destination}")
    return int(report["summary"]["verdicts"]["REJECT"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
