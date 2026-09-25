"""Narrow, offline final-answer-ring geometry evidence; never a semantic pass.

Only G-131/G-134 sources with pinned, vetted static expanding-red-ring evidence
are eligible. Candidate ambiguity abstains. A confident contradiction vetoes an
otherwise positive visual review; a measurement can never promote a rejection.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from .client import sha256

VERSION = "selector-answer-ring-geometry-v1"
POLICY = {
    "version": VERSION,
    "families": ["G-131", "G-134"],
    "source_measurement_versions": ["native-static-annotation-v3"],
    "thresholds": [[130, 25], [150, 45], [170, 65]],
    "changed_pixel_delta": 30,
    "extent_relative_tolerance": 0.15,
    "radial_band_relative_tolerance": 0.75,
    "minimum_size_error_active_720px": 3,
    "center_fraction_tolerance": 0.015,
    "required_agreement": "All three threshold trials must establish the same violation",
    "abstention": (
        "No additional geometric pass or failure; retained visual review remains advisory"
    ),
}


class Abstain(ValueError):
    pass


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def policy_identity():
    value = {"policy": POLICY, "implementation_sha256": sha256(Path(__file__))}
    return {**value, "policy_sha256": digest(value)}


def read(path):
    return json.loads(path.read_text())


def pinned_path(root, relative):
    result = (root / relative).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError("Measurement evidence escapes campaign root")
    return result


def dependencies(root: Path, item: dict, video: Path, review: Path):
    supplement = root / "inputs" / item["family"] / item["sample"] / "recovered-geometry.json"
    source = root / "source" / item.get("source_prefix", "missing") / "ground_truth.mp4"
    result = {
        "policy_sha256": policy_identity()["policy_sha256"],
        "provider_review_sha256": sha256(review),
        "candidate_sha256": sha256(video),
        "source_native_sha256": item.get("source_sha256"),
        "source_actual_sha256": sha256(source) if source.is_file() else None,
        "active_box": item.get("box"),
        "supplement_sha256": sha256(supplement) if supplement.is_file() else None,
    }
    if supplement.is_file():
        data = read(supplement)
        artifact = data.get("measurement_artifact")
        path = pinned_path(root, artifact) if artifact else None
        result["measurement_sha256"] = sha256(path) if path and path.is_file() else None
    return result


def endpoints(path):
    capture = cv2.VideoCapture(str(path))
    first = last = None
    count = 0
    try:
        expected = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if first is None:
                first = frame.copy()
            last = frame
            count += 1
    finally:
        capture.release()
    if first is None or count < 2 or count != expected:
        raise Abstain("Incomplete endpoint decode")
    return first, last


def ring_trial(first, final, expected_center, expected_extent, threshold, *, source=False):
    height, width = final.shape[:2]
    yy, xx = np.indices((height, width))
    region = np.hypot(xx - expected_center[0], yy - expected_center[1]) < 0.925 * expected_extent
    b, g, r = (final[:, :, i].astype(np.int16) for i in range(3))
    minimum_r, channel_gap = threshold
    red = (r > minimum_r) & (r - g > channel_gap) & (r - b > channel_gap)
    changed = (
        np.max(np.abs(final.astype(np.int16) - first.astype(np.int16)), axis=2)
        > POLICY["changed_pixel_delta"]
    )
    mask = (red & changed & region).astype(np.uint8)
    if int(mask.sum()) < 80:
        raise Abstain("Insufficient isolated changed-red ring pixels")
    if not source:
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        contours, hierarchy = cv2.findContours(closed, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is None:
            raise Abstain("Candidate does not expose a closed annular component")
        choices = []
        for i, contour in enumerate(contours):
            child = int(hierarchy[0][i][2])
            if hierarchy[0][i][3] != -1 or child < 0:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            outer = cv2.contourArea(contour)
            inner = cv2.contourArea(contours[child])
            perimeter = cv2.arcLength(contour, True)
            if (
                min(w, h) >= 16
                and outer > 100
                and inner / max(outer, 1) >= 0.18
                and 0.90 <= w / h <= 1.10
                and 4 * np.pi * outer / max(perimeter**2, 1) >= 0.72
            ):
                choices.append(contour)
        if len(choices) != 1:
            raise Abstain("Ring identity is ambiguous or not a near-circular annulus")
        component = np.zeros_like(mask)
        cv2.drawContours(component, choices, 0, 1, -1)
        stray = mask & (1 - component)
        n, _, stats, _ = cv2.connectedComponentsWithStats(stray, 8)
        if any(stats[i, cv2.CC_STAT_AREA] > 20 for i in range(1, n)):
            raise Abstain("Other changed-red components contaminate the target region")
        mask &= component
    y, x = np.where(mask)
    bbox = [int(x.min()), int(y.min()), int(x.max() - x.min() + 1), int(y.max() - y.min() + 1)]
    center = [bbox[0] + (bbox[2] - 1) / 2, bbox[1] + (bbox[3] - 1) / 2]
    radii = np.hypot(x - center[0], y - center[1])
    low, median, high = np.quantile(radii, [0.05, 0.5, 0.95])
    angles = np.mod(np.arctan2(y - center[1], x - center[0]), 2 * np.pi)
    coverage = len(np.unique((angles / (2 * np.pi) * 72).astype(int))) / 72
    if coverage < 0.90 or high - low > median * 0.55:
        raise Abstain("Changed-red support is not an unambiguous circular band")
    return {
        "bbox": bbox,
        "center": center,
        "median_radius_px": float(median),
        "radial_band_width_px": float(high - low),
        "angular_coverage": coverage,
        "changed_red_pixels": len(x),
    }


def compare_frames(source_first, source_last, candidate_first, candidate_last, measurement):
    """Inputs already use the authoritative active-image crop, never registration."""
    sh, sw = source_first.shape[:2]
    ch, cw = candidate_first.shape[:2]
    center = measurement["center_native_px"]
    extent = max(measurement["final_bbox_native_px"][2:])
    expected_center = [center[0] * cw / sw, center[1] * ch / sh]
    source_trials, candidate_trials, comparisons = [], [], []
    for threshold in POLICY["thresholds"]:
        original = ring_trial(source_first, source_last, center, extent, threshold, source=True)
        natural = ring_trial(
            candidate_first, candidate_last, expected_center, extent * cw / sw, threshold
        )
        source_trials.append(original)
        candidate_trials.append(natural)
        expected_size = np.array(original["bbox"][2:]) * [cw / sw, ch / sh]
        actual_size = np.array(natural["bbox"][2:])
        extent_ratio = actual_size / expected_size
        source_band = original["radial_band_width_px"] * cw / sw
        band_ratio = natural["radial_band_width_px"] / source_band
        center_delta = np.array(natural["center"]) / [cw, ch] - np.array(original["center"]) / [
            sw,
            sh,
        ]
        minimum_error = POLICY["minimum_size_error_active_720px"] * cw / 720
        comparisons.append(
            {
                "extent_ratio": extent_ratio.tolist(),
                "band_ratio": float(band_ratio),
                "center_fraction_delta": center_delta.tolist(),
                "extent_violation": bool(
                    np.any(
                        (np.abs(extent_ratio - 1) > POLICY["extent_relative_tolerance"])
                        & (np.abs(actual_size - expected_size) > minimum_error)
                    )
                ),
                "band_violation": bool(
                    abs(band_ratio - 1) > POLICY["radial_band_relative_tolerance"]
                    and abs(natural["radial_band_width_px"] - source_band) > minimum_error
                ),
                "center_violation": bool(
                    np.max(np.abs(center_delta)) > POLICY["center_fraction_tolerance"]
                ),
            }
        )
    for trials in (source_trials, candidate_trials):
        boxes = np.array([x["bbox"] for x in trials])
        bands = np.array([x["radial_band_width_px"] for x in trials])
        if np.max(np.ptp(boxes[:, 2:], axis=0) / np.median(boxes[:, 2:], axis=0)) > 0.06:
            raise Abstain("Ring extent is unstable across thresholds")
        if np.ptp(bands) > max(2, 0.6 * np.median(bands)):
            raise Abstain("Ring band is unstable across thresholds, possibly a soft glow")
    failures = []
    for name, explanation in (
        ("extent_violation", "Measured final answer-ring extent differs from the native source"),
        ("band_violation", "Measured final answer-ring thickness differs from the native source"),
        ("center_violation", "Measured final answer-ring center differs from the native source"),
    ):
        if all(x[name] for x in comparisons):
            failures.append({"severity": "major", "observation": explanation})
        elif any(x[name] for x in comparisons):
            raise Abstain("Threshold trials disagree about a possible geometry error")
    return {
        "status": "fail" if failures else "within_tolerance",
        "confident": True,
        "source_trials": source_trials,
        "candidate_trials": candidate_trials,
        "comparisons": comparisons,
        "issues": failures,
    }


def measure(root: Path, item: dict, video: Path):
    result = {
        "version": VERSION,
        "policy": policy_identity(),
        "status": "abstain",
        "source_eligible": False,
        "confident": False,
        "issues": [],
        "scope": "Final red answer-ring geometry only; no count, timing, realism or semantic pass",
    }
    try:
        if item["family"] not in POLICY["families"]:
            raise Abstain("Family outside the explicit G-131/G-134 scope")
        supplement = root / "inputs" / item["family"] / item["sample"] / "recovered-geometry.json"
        if not supplement.is_file():
            raise Abstain("No vetted static source-ring evidence")
        data = read(supplement)
        measured = data.get("static_annotation_measurement", {})
        if (
            measured.get("version") not in POLICY["source_measurement_versions"]
            or measured.get("status") != "measured"
            or measured.get("kind") != "expanding_red_answer_ring"
            or measured.get("static_outside_annotation_at_tolerance") is not True
        ):
            raise Abstain("Source is outside the vetted static expanding-ring scope")
        path = pinned_path(root, data["measurement_artifact"])
        if sha256(path) != data["measurement_sha256"] or read(path) != measured:
            raise ValueError("Pinned source-ring measurement changed")
        source = root / "source" / item["source_prefix"] / "ground_truth.mp4"
        if (
            sha256(source) != item["source_sha256"]
            or measured["source_sha256"] != item["source_sha256"]
        ):
            raise ValueError("Pinned native source changed")
        result.update(
            source_eligible=True,
            source_sha256=item["source_sha256"],
            source_measurement_sha256=sha256(path),
            candidate_sha256=sha256(video),
        )
        first, last = endpoints(source)
        candidate_first, candidate_last = endpoints(video)
        box = item["box"]
        ch, cw = candidate_first.shape[:2]
        if abs((cw / ch) / (box["canvas_width"] / box["canvas_height"]) - 1) > 0.01:
            raise Abstain("Candidate aspect ratio does not preserve the authoritative canvas")
        sx, sy = cw / box["canvas_width"], ch / box["canvas_height"]
        x, y, w, h = (
            round(box[k] * (sx if k in {"x", "width"} else sy))
            for k in ("x", "y", "width", "height")
        )
        if min(w, h) <= 0 or min(x, y) < 0 or x + w > cw or y + h > ch:
            raise Abstain("Invalid active candidate crop")
        result.update(
            compare_frames(
                first,
                last,
                candidate_first[y : y + h, x : x + w],
                candidate_last[y : y + h, x : x + w],
                measured,
            )
        )
    except (Abstain, KeyError, FileNotFoundError, cv2.error) as exc:
        result.update(status="abstain", reason=str(exc), confident=False, issues=[])
    return result
