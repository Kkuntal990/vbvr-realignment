"""Decision rules and image measurements; no model calls or task-specific priors."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab

GATES = ("initial", "identity", "attributes", "final", "transition", "ending")
QUALITIES = ("clarity", "appearance", "temporal", "motion")
STATUSES = {"PASS", "FAIL", "REVIEW"}


def digest(path: Path) -> str:
    """Return a streaming SHA256 checksum."""
    result = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Atomically save JSON, refusing NaN and infinity."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def check(status: str, reason: str, **evidence: Any) -> dict[str, Any]:
    """Build a typed gate result."""
    if status not in STATUSES:
        raise ValueError(f"Unknown gate status: {status}")
    return {"status": status, "reason": reason, **evidence}


def verdict(checks: dict[str, dict], qualities: dict[str, dict]) -> str:
    """Apply non-compensatory acceptance; missing evidence never passes."""
    required = ("file", "provenance", *GATES)
    statuses = [checks.get(key, {}).get("status", "REVIEW") for key in required]
    # Numeric measurements are additional mandatory gates when applicable.
    statuses += [v.get("status", "REVIEW") for k, v in checks.items() if k not in required]
    scores = [qualities.get(key, {}).get("score") for key in QUALITIES]
    if "FAIL" in statuses or any(type(s) is int and 1 <= s <= 2 for s in scores):
        return "FAIL"
    if all(s == "PASS" for s in statuses) and all(type(s) is int and 4 <= s <= 5 for s in scores):
        return "PASS"
    return "REVIEW"


def validate_judgment(value: dict, duration: float) -> dict:
    """Reject incomplete, out-of-range, or unsupported affirmative model output."""
    gates = value.get("checks", {})
    if set(gates) != set(GATES):
        raise ValueError("Judge must return each semantic gate exactly once")
    for name, gate in gates.items():
        if gate.get("status") not in STATUSES or not isinstance(gate.get("reason"), str):
            raise ValueError(f"Malformed gate: {name}")
        times = gate.get("times", [])
        if not isinstance(times, list) or any(
            type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= duration + 0.1
            for t in times
        ):
            raise ValueError(f"Invalid evidence timestamps: {name}")
        if gate["status"] != "REVIEW" and (not times or not gate["reason"].strip()):
            raise ValueError(f"A decisive gate needs timestamped evidence: {name}")
    return gates


def validate_observation(value: dict) -> dict:
    """Validate independent quality observations before using their ratings."""
    quality = value.get("quality", {})
    if set(quality) != set(QUALITIES):
        raise ValueError("Observer must return all four quality dimensions")
    for name, rating in quality.items():
        score = rating.get("score")
        if type(score) is not int or not 0 <= score <= 5 or not rating.get("reason"):
            raise ValueError(f"Invalid quality rating: {name}")
        # Zero is the API schema's explicit unavailable judgment.
        if score == 0:
            rating["score"] = None
    return value


def color_delta(rgb: np.ndarray, target: list[int]) -> np.ndarray:
    """CIEDE2000 under a shared sRGB/D65 pipeline; no answer-based correction."""
    lab = rgb2lab(np.asarray(rgb, dtype=float) / 255.0)
    reference = rgb2lab(np.asarray(target, dtype=float).reshape(1, 1, 3) / 255.0)[0, 0]
    return deltaE_ciede2000(lab, np.broadcast_to(reference, lab.shape))


def color_measurement(frames: list[np.ndarray], bbox: list[float], target: list[int]) -> dict:
    """Measure a uniquely identified result's interior, never search for the target color.

    The bounding box must come from a candidate-only observation. The ellipse samples
    the central 55% of the box, reducing contamination from edges and contact shadows.
    High spatial/temporal dispersion causes abstention rather than cherry-picking pixels.
    """
    if len(bbox) != 4 or not all(isinstance(x, (float, int)) for x in bbox):
        return check("REVIEW", "No unique observed result region")
    x0, y0, x1, y1 = bbox
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        return check("REVIEW", "Invalid result bounding box")
    colors, dispersions, distances = [], [], []
    for rgb in frames:
        h, w = rgb.shape[:2]
        cx, cy = (x0 + x1) * w / 2, (y0 + y1) * h / 2
        rx, ry = (x1 - x0) * w * 0.275, (y1 - y0) * h * 0.275
        if min(rx, ry) < 3:
            return check("REVIEW", "Result region too small for reliable color measurement")
        yy, xx = np.ogrid[:h, :w]
        mask = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
        pixels = rgb[mask]
        representative = np.median(pixels, axis=0)
        colors.append(representative.tolist())
        distances.append(float(color_delta(representative.reshape(1, 1, 3), target)[0, 0]))
        dispersion = color_delta(pixels.reshape(1, -1, 3), representative.tolist())
        dispersions.append(float(np.percentile(dispersion, 90)))
    if not distances:
        return check("REVIEW", "Terminal color frames unavailable")
    evidence = {
        "bbox": bbox,
        "target_rgb": target,
        "observed_rgb": colors,
        "delta_e00": distances,
        "within_region_p90_delta_e00": dispersions,
        "threshold": 5.0,
        "method": "observed-region interior median, sRGB/D65 CIEDE2000",
    }
    if max(dispersions) > 10 or max(distances) - min(distances) > 5:
        return check(
            "REVIEW", "Region is heterogeneous or changes during the final hold", **evidence
        )
    if max(distances) <= 5:
        return check(
            "PASS", "All inspected terminal result colors meet pilot delta-E <=5", **evidence
        )
    if min(distances) > 7:
        return check(
            "FAIL", "Terminal result color is beyond the pilot tolerance and guard band", **evidence
        )
    return check(
        "REVIEW", "Color measurement is near the provisional decision boundary", **evidence
    )


def refracted_angle(frames: list[np.ndarray], bbox: list[float], target: float) -> dict:
    """Measure a thin, chromatic refracted ray in an independently observed region.

    Only approximately overhead shots with a horizontal interface are eligible. Other
    views need a calibrated projection and must be sent for review by the caller.
    """
    if len(bbox) != 4 or not (0 <= bbox[0] < bbox[2] <= 1 and 0 <= bbox[1] < bbox[3] <= 1):
        return check("REVIEW", "No valid observed refracted-ray region")
    angles, residuals = [], []
    for rgb in frames:
        h, w = rgb.shape[:2]
        x0, y0, x1, y1 = [int(v * s) for v, s in zip(bbox, (w, h, w, h))]
        crop = rgb[y0:y1, x0:x1]
        hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
        # Narrow red/blue support. A broad red/orange range includes warm wooden
        # backgrounds and can drown out an otherwise clear red laser in its box.
        # Orange rays and white caustics remain unsupported; do not force a fit.
        mask = (
            ((hsv[..., 0] < 6) | (hsv[..., 0] > 174) | ((hsv[..., 0] > 95) & (hsv[..., 0] < 135)))
            & (hsv[..., 1] > 120)
            & (hsv[..., 2] > 100)
        )
        ys, xs = np.where(mask)
        if len(ys) < 25 or np.ptp(ys) < 0.1 * h or mask.mean() > 0.2:
            return check("REVIEW", "No isolated long chromatic ray in the observed region")
        unique_y = np.unique(ys)
        centers = np.array([np.median(xs[ys == y]) for y in unique_y])
        slope, intercept = np.polyfit(unique_y, centers, 1)
        residual = float(np.sqrt(np.mean((centers - slope * unique_y - intercept) ** 2)))
        if residual > 2.5:
            return check(
                "REVIEW", "Ray extraction is not a reliable straight line", residual_px=residual
            )
        angles.append(float(np.degrees(np.arctan(slope))))
        residuals.append(residual)
    errors = [abs(a - target) for a in angles]
    evidence = {
        "angles_degrees_from_downward_normal": angles,
        "target_degrees": target,
        "errors_degrees": errors,
        "fit_residual_px": residuals,
        "threshold_degrees": 3.0,
    }
    if not errors or max(angles) - min(angles) > 1.5:
        return check("REVIEW", "Refracted-ray direction is unstable/unmeasurable", **evidence)
    if max(errors) <= 2.5:
        return check(
            "PASS", "Angle meets the 3-degree pilot tolerance with a 0.5-degree guard", **evidence
        )
    if min(errors) > 3.5:
        return check("FAIL", "Refracted angle exceeds tolerance and guard band", **evidence)
    return check("REVIEW", "Angle lies near the provisional decision boundary", **evidence)


def ball_endpoint(frames: list[np.ndarray], parameters: dict) -> dict:
    """Locate a unique green ball globally, normalize a square viewport, and compare endpoint.

    This detector never uses the expected location to choose an object. Its supported
    domain is the fixed, square, overhead O-15 scene, optionally with black side bars.
    Ambiguous green scenery, perspective changes, and unstable localization abstain.
    """
    objects = parameters.get("objects", [])
    if len(objects) != 1 or "final_center" not in objects[0]:
        return check("REVIEW", "No unique ball endpoint in source metadata")
    target = np.array(objects[0]["final_center"], dtype=float) / 1024
    tolerance = objects[0].get("radius", 30) / 1024
    locations, errors = [], []
    for rgb in frames:
        height, width = rgb.shape[:2]
        # Detect only black letterboxing; preserve actual scene geometry inside it.
        active = np.mean(rgb.max(axis=2) > 20, axis=0) > 0.1
        columns = np.flatnonzero(active)
        if not len(columns):
            return check("REVIEW", "No visible viewport")
        left, right = int(columns[0]), int(columns[-1] + 1)
        if abs((right - left) / height - 1) > 0.04:
            return check("REVIEW", "Endpoint needs a calibrated non-square/perspective projection")
        crop = rgb[:, left:right]
        hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
        mask = (
            (hsv[..., 0] >= 38) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 100) & (hsv[..., 2] > 55)
        ).astype(np.uint8)
        count, _, stats, centers = cv2.connectedComponentsWithStats(mask, 8)
        found = []
        for i in range(1, count):
            _, _, bw, bh, area = stats[i]
            if 0.0005 <= area / mask.size <= 0.025 and 0.5 <= bw / max(bh, 1) <= 2:
                found.append(centers[i] / np.array([right - left, height]))
        if len(found) != 1:
            return check("REVIEW", "Green-ball localization is ambiguous", components=len(found))
        locations.append(found[0].tolist())
        errors.append(float(np.linalg.norm(found[0] - target)))
    evidence = {
        "observed_centers_scene_normalized": locations,
        "target_center_scene_normalized": target.tolist(),
        "distance_scene_widths": errors,
        "tolerance_scene_widths": tolerance,
        "tolerance_basis": "one source ball radius; provisional",
        "assumption": "square overhead viewport with preserved scene extent",
    }
    if not errors or np.max(np.ptp(locations, axis=0)) > 0.015:
        return check("REVIEW", "Ball does not hold a stable measured endpoint", **evidence)
    if max(errors) < tolerance - 0.005:
        return check("PASS", "Endpoint within one source ball radius, with guard band", **evidence)
    if min(errors) > tolerance + 0.005:
        return check("FAIL", "Measured endpoint is outside the target tolerance", **evidence)
    return check("REVIEW", "Endpoint lies near the provisional tolerance", **evidence)
