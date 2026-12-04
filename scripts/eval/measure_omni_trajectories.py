"""Supplement visual rankings with observable colored-object trajectories.

No score or ranking is overwritten. Tracking assumptions and missing detections remain visible.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def discrete_frechet(left: np.ndarray, right: np.ndarray) -> float:
    """Compute the ordered curve distance, allowing different speeds and pauses."""
    if not len(left) or not len(right):
        raise ValueError("Two nonempty trajectories are required")
    distances = np.linalg.norm(left[:, None, :] - right[None, :, :], axis=2)
    previous = np.full(len(right), np.inf)
    for i in range(len(left)):
        current = np.full(len(right), np.inf)
        for j in range(len(right)):
            if i == j == 0:
                current[j] = distances[i, j]
            else:
                candidates = []
                if i:
                    candidates.append(previous[j])
                if j:
                    candidates.append(current[j - 1])
                if i and j:
                    candidates.append(previous[j - 1])
                current[j] = max(min(candidates), distances[i, j])
        previous = current
    return float(previous[-1])


def viewport(frame: np.ndarray, aspect: float = 1.0) -> tuple[int, int, int, int] | None:
    """Remove verified black sidebars only; do not fit a scene to the expected answer."""
    height, width = frame.shape[:2]
    if abs(width / height - aspect) < 0.002:
        return 0, 0, width, height
    if width / height > aspect:
        inner_width = round(height * aspect)
        left = (width - inner_width) // 2
        right = left + inner_width
        bars = [frame[:, :left], frame[:, right:]]
        box = left, 0, right, height
    else:
        inner_height = round(width / aspect)
        top = (height - inner_height) // 2
        bottom = top + inner_height
        bars = [frame[:top], frame[bottom:]]
        box = 0, top, width, bottom
    if all(bar.size and np.quantile(bar, 0.99) < 8 for bar in bars):
        return box
    return None


def center(frame: np.ndarray, detector: str) -> list[float] | None:
    """Find a unique observed component, without consulting expected positions."""
    small = cv2.resize(frame, (512, 512), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    hue, saturation, value = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    if detector == "green_outline":
        mask = ((hue >= 42) & (hue <= 87) & (saturation >= 185) & (value >= 110)).astype(
            "uint8"
        ) * 255
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if not (0.12 <= w / 512 <= 0.28 and 0.12 <= h / 512 <= 0.28 and 0.7 < w / h < 1.4):
                continue
            fill = np.mean(mask[y : y + h, x : x + w] > 0)
            if fill < 0.025 or fill > 0.4 or cv2.contourArea(contour) / (w * h) < 0.6:
                continue
            candidates.append([(x + w / 2) / 512, (y + h / 2) / 512])
    elif detector == "red_object":
        mask = (((hue <= 12) | (hue >= 172)) & (saturation >= 150) & (value >= 90)).astype(
            "uint8"
        ) * 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        for contour in contours:
            area = cv2.contourArea(contour)
            perimeter = cv2.arcLength(contour, True)
            x, y, w, h = cv2.boundingRect(contour)
            if not (0.00015 <= area / (512 * 512) <= 0.04 and 0.5 <= w / h <= 2):
                continue
            if perimeter == 0 or 4 * np.pi * area / (perimeter * perimeter) < 0.4:
                continue
            moments = cv2.moments(contour)
            if moments["m00"]:
                candidates.append(
                    [moments["m10"] / moments["m00"] / 512, moments["m01"] / moments["m00"] / 512]
                )
    else:
        raise ValueError(detector)
    return candidates[0] if len(candidates) == 1 else None


def track(video: Path, detector: str, aspect: float = 1.0) -> dict:
    """Measure every decoded frame; missing/ambiguous detections are not interpolated."""
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    points, box = [], None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if box is None:
            box = viewport(frame, aspect)
            if box is None:
                cap.release()
                return {"status": "unsupported_viewport", "points": [], "coverage": 0}
        x0, y0, x1, y1 = box
        point = center(frame[y0:y1, x0:x1], detector)
        if point is not None:
            point[1] *= (y1 - y0) / (x1 - x0)
        points.append(point)
    cap.release()
    valid = sum(p is not None for p in points)
    return {
        "status": "tracked",
        "detector": detector,
        "fps": fps,
        "viewport_xyxy": box,
        "source_scene_aspect": aspect,
        "points": points,
        "frames": len(points),
        "coverage": valid / len(points) if points else 0,
    }


def resample_polyline(points: np.ndarray, step: float = 0.005) -> np.ndarray:
    """Densify observed line segments to reduce unequal frame-sampling effects."""
    if len(points) == 1:
        return points
    distances = np.linalg.norm(np.diff(points, axis=0), axis=1)
    points = points[np.r_[True, distances > 1e-10]]
    if len(points) == 1:
        return points
    cumulative = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    locations = np.unique(np.r_[cumulative, np.arange(0.0, cumulative[-1], step)])
    return np.column_stack([np.interp(locations, cumulative, points[:, d]) for d in range(2)])


def compare_tracks(source: dict, candidate: dict, allow_terminal_absence: bool = False) -> dict:
    """Report distances only when both endpoints and at least 95% of frames are observed."""
    for track_data in [source, candidate]:
        points = track_data["points"]
        visible = [i for i, p in enumerate(points) if p is not None]
        prefix_coverage = len(visible) / (visible[-1] + 1) if visible else 0
        invalid = not points or points[0] is None
        invalid |= (
            prefix_coverage < 0.95
            if allow_terminal_absence
            else (track_data["coverage"] < 0.95 or bool(points and points[-1] is None))
        )
        if invalid:
            return {
                "status": "unresolved",
                "reason": "Unique detection coverage or required endpoints insufficient",
            }
    a = np.asarray([p for p in source["points"] if p is not None])
    b = np.asarray([p for p in candidate["points"] if p is not None])
    return {
        "status": "measured_under_assumptions",
        "units": "fraction_of_scene_width",
        "initial_center_error": float(np.linalg.norm(a[0] - b[0])),
        "final_center_error": (
            float(np.linalg.norm(a[-1] - b[-1]))
            if source["points"][-1] is not None and candidate["points"][-1] is not None
            else None
        ),
        "last_visible_center_error": float(np.linalg.norm(a[-1] - b[-1])),
        "terminal_detection_matches": (
            (source["points"][-1] is None) == (candidate["points"][-1] is None)
        ),
        "discrete_frechet": discrete_frechet(a, b),
        "polyline_frechet_approximation": discrete_frechet(
            resample_polyline(a), resample_polyline(b)
        ),
        "polyline_resampling_step": 0.005,
        "reference_max_frame_step": float(np.max(np.linalg.norm(np.diff(a, axis=0), axis=1))),
        "candidate_max_frame_step": float(np.max(np.linalg.norm(np.diff(b, axis=0), axis=1))),
        "reference_extent_xy": np.ptp(a, axis=0).tolist(),
        "candidate_extent_xy": np.ptp(b, axis=0).tolist(),
    }


def main() -> None:
    """Measure supported G-22, O-32 and O-62 clips as an independent diagnostic."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.run / "manifest.json").read_text())
    directory = args.run / "trajectory-diagnostics-v2"
    directory.mkdir(exist_ok=True)
    sources, records = {}, []
    for item in manifest["items"]:
        if item["family"] not in {"G-22", "O-32", "O-62"}:
            continue
        detector = "green_outline" if item["family"] == "G-22" else "red_object"
        key = item["reference_sha256"], detector
        cap = cv2.VideoCapture(item["reference"])
        aspect = cap.get(cv2.CAP_PROP_FRAME_WIDTH) / cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        cap.release()
        if key not in sources:
            sources[key] = track(Path(item["reference"]), detector, aspect)
        source = sources[key]
        candidate = track(Path(item["video"]), detector, aspect)
        result = {
            "id": item["id"],
            "family": item["family"],
            "detector": detector,
            "candidate_sha256": item["sha256"],
            "reference_sha256": key[0],
            "measurement": compare_tracks(source, candidate, item["family"] == "O-62"),
            "reference": source,
            "candidate": candidate,
            "assumptions": (
                "Fixed scene with native source aspect and verified black padding; "
                "unique chromatic "
                "outline/object. Component identity and absence of camera motion require "
                "visual audit. No target-location matching or scene registration. "
                "A small distance is not a task certificate. Polyline interpolation assumes motion "
                "between detections and cannot certify continuity through a jump; max frame steps "
                "are reported. O-62's reference ends with the object absent, so visible-prefix "
                "curves and terminal detection agreement are reported without inventing "
                "an endpoint."
            ),
            "changes_to_primary_ranking": None,
        }
        (directory / f"{item['id']}.json").write_text(json.dumps(result, indent=2) + "\n")
        records.append({k: result[k] for k in ["id", "family", "detector", "measurement"]})
        print(item["id"], result["measurement"], flush=True)
    (directory / "summary.json").write_text(json.dumps(records, indent=2) + "\n")
    (directory / "implementation.py").write_bytes(Path(__file__).read_bytes())


if __name__ == "__main__":
    main()
