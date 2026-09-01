#!/usr/bin/env python3
"""Fail-closed fidelity gate for the masked natural-proxy VACE smoke.

The accepted natural proxy is the semantic ground truth for this construction test.
VACE may redraw only the declared per-frame halo.  The task-bearing object cores and
every pixel outside that halo must remain the same, up to H.264 encode noise.  Family
detectors then re-extract the coloured task state from every output frame.  A conservative
in-halo delta gate also rejects visible generated blobs: permission to edit a region is
not permission to replace it with an unrelated texture.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np

PASS = "PASS"
FAIL = "FAIL"

OUTSIDE_P99_MAX = 10.0
OUTSIDE_LARGE_ERROR_FRACTION_MAX = 0.002
CORE_P95_MAX = 10.0
CORE_LARGE_ERROR_FRACTION_MAX = 0.03
EDITABLE_P95_MAX = 48.0
EDITABLE_LARGE_ERROR_FRACTION_MAX = 0.10
MASK_IOU_MIN = 0.94
MASK_COVERAGE_MIN = 0.96
MASK_EXTRA_FRACTION_MAX = 0.025
CENTROID_P95_MAX_PX = 3.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/masked-vace-smoke"))
    return parser.parse_args()


def read_video(path: Path, expected_frames: int | None = None) -> np.ndarray:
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
    if expected_frames is not None and len(frames) != expected_frames:
        raise RuntimeError(f"{path} decoded {len(frames)} frames, expected {expected_frames}")
    return np.stack(frames)


def probe_video(path: Path) -> dict[str, str]:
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


def detector_mask(frame: np.ndarray, layout: dict[str, Any]) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    for detector in layout["detectors"]:
        for interval in detector["hsv"]:
            lower = np.asarray(interval["hsv_lo"], dtype=np.uint8)
            upper = np.asarray(interval["hsv_hi"], dtype=np.uint8)
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv, lower, upper))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0


def mask_centroid(mask: np.ndarray) -> np.ndarray | None:
    """Return the full task-mask centroid, including all same-class objects."""
    rows, columns = np.nonzero(mask)
    if not len(rows):
        return None
    return np.asarray([columns.mean(), rows.mean()], dtype=np.float32)


def contract_gate(candidate: Path, spec: dict[str, Any]) -> dict[str, Any]:
    if not candidate.is_file():
        return {"status": FAIL, "reason": "candidate is missing"}
    stream = probe_video(candidate)
    expected = {
        "codec_name": "h264",
        "width": str(spec["width"]),
        "height": str(spec["height"]),
        "pix_fmt": "yuv420p",
        "avg_frame_rate": f"{spec['fps']}/1",
        "nb_read_frames": str(spec["native_frames"]),
    }
    actual = {key: str(stream.get(key)) for key in expected}
    mismatches = {
        key: {"expected": value, "actual": actual[key]}
        for key, value in expected.items()
        if actual[key] != value
    }
    return {
        "status": PASS if not mismatches else FAIL,
        "stream": stream,
        "mismatches": mismatches,
        "reason": "" if not mismatches else "native video contract changed",
    }


def immutable_pixel_gate(
    candidate: np.ndarray,
    proxy: np.ndarray,
    editable_mask: np.ndarray,
    core: np.ndarray,
) -> dict[str, Any]:
    error = np.max(np.abs(candidate.astype(np.int16) - proxy.astype(np.int16)), axis=3).astype(
        np.float32
    )
    outside = ~editable_mask
    outside_error = error[outside]
    core_error = error[core]
    outside_p99 = float(np.percentile(outside_error, 99))
    outside_large = float(np.mean(outside_error > 16))
    core_p95 = float(np.percentile(core_error, 95)) if core_error.size else float("inf")
    core_large = float(np.mean(core_error > 16)) if core_error.size else 1.0
    passed = (
        outside_p99 <= OUTSIDE_P99_MAX
        and outside_large <= OUTSIDE_LARGE_ERROR_FRACTION_MAX
        and core_p95 <= CORE_P95_MAX
        and core_large <= CORE_LARGE_ERROR_FRACTION_MAX
    )
    reasons = []
    if outside_p99 > OUTSIDE_P99_MAX:
        reasons.append("static/non-editable pixels changed")
    if outside_large > OUTSIDE_LARGE_ERROR_FRACTION_MAX:
        reasons.append("large changes escaped the halo")
    if core_p95 > CORE_P95_MAX or core_large > CORE_LARGE_ERROR_FRACTION_MAX:
        reasons.append("task-bearing object pixels changed")
    return {
        "status": PASS if passed else FAIL,
        "outside_p99_abs_error": round(outside_p99, 3),
        "outside_fraction_abs_error_gt_16": round(outside_large, 7),
        "core_p95_abs_error": round(core_p95, 3),
        "core_fraction_abs_error_gt_16": round(core_large, 7),
        "reason": "; ".join(reasons),
    }


def editable_appearance_gate(
    candidate: np.ndarray,
    proxy: np.ndarray,
    editable_mask: np.ndarray,
) -> dict[str, Any]:
    """Reject conspicuous generated patches even when they stay inside the halo.

    The proxy is already an accepted natural rendering, so a local refinement should
    remain close to it.  These two robust limits are deliberately permissive of subtle
    relighting and contact shadows but reject the broad grey blobs observed in the
    masked-VACE billiards smoke.
    """
    error = np.max(np.abs(candidate.astype(np.int16) - proxy.astype(np.int16)), axis=3).astype(
        np.float32
    )
    editable_error = error[editable_mask]
    if not editable_error.size:
        return {"status": FAIL, "reason": "editable mask is empty"}
    p95 = float(np.percentile(editable_error, 95))
    large_fraction = float(np.mean(editable_error > 32))
    passed = p95 <= EDITABLE_P95_MAX and large_fraction <= EDITABLE_LARGE_ERROR_FRACTION_MAX
    reasons = []
    if p95 > EDITABLE_P95_MAX:
        reasons.append("large appearance change inside the editable halo")
    if large_fraction > EDITABLE_LARGE_ERROR_FRACTION_MAX:
        reasons.append("generated patch replaces too much accepted proxy texture")
    return {
        "status": PASS if passed else FAIL,
        "editable_p95_abs_error": round(p95, 3),
        "editable_fraction_abs_error_gt_32": round(large_fraction, 7),
        "reason": "; ".join(reasons),
    }


def semantic_mask_gate(
    candidate: np.ndarray,
    proxy: np.ndarray,
    layout: dict[str, Any],
) -> dict[str, Any]:
    ious: list[float] = []
    coverages: list[float] = []
    extras: list[float] = []
    centroid_errors: list[float] = []
    proxy_components: list[int] = []
    candidate_components: list[int] = []
    missing_centroids = 0
    for proxy_frame, candidate_frame in zip(proxy, candidate):
        expected = detector_mask(proxy_frame, layout)
        observed = detector_mask(candidate_frame, layout)
        intersection = int(np.count_nonzero(expected & observed))
        union = int(np.count_nonzero(expected | observed))
        expected_area = max(1, int(np.count_nonzero(expected)))
        observed_area = max(1, int(np.count_nonzero(observed)))
        ious.append(intersection / max(1, union))
        coverages.append(intersection / expected_area)
        extras.append(int(np.count_nonzero(observed & ~expected)) / observed_area)
        proxy_components.append(cv2.connectedComponents(expected.astype(np.uint8))[0] - 1)
        candidate_components.append(cv2.connectedComponents(observed.astype(np.uint8))[0] - 1)
        expected_centroid = mask_centroid(expected)
        observed_centroid = mask_centroid(observed)
        if expected_centroid is None or observed_centroid is None:
            missing_centroids += 1
        else:
            centroid_errors.append(float(np.linalg.norm(observed_centroid - expected_centroid)))

    iou_min = min(ious)
    coverage_min = min(coverages)
    extra_max = max(extras)
    centroid_p95 = float(np.percentile(centroid_errors, 95)) if centroid_errors else float("inf")
    component_mismatches = sum(
        left != right for left, right in zip(proxy_components, candidate_components)
    )
    passed = (
        iou_min >= MASK_IOU_MIN
        and coverage_min >= MASK_COVERAGE_MIN
        and extra_max <= MASK_EXTRA_FRACTION_MAX
        and centroid_p95 <= CENTROID_P95_MAX_PX
        and missing_centroids == 0
        and component_mismatches == 0
    )
    reasons = []
    if iou_min < MASK_IOU_MIN or coverage_min < MASK_COVERAGE_MIN:
        reasons.append("task-object shape or colour was not preserved")
    if extra_max > MASK_EXTRA_FRACTION_MAX:
        reasons.append("extra task-coloured pixels appeared")
    if centroid_p95 > CENTROID_P95_MAX_PX:
        reasons.append("task-object path moved")
    if missing_centroids:
        reasons.append("task object was not detected in every frame")
    if component_mismatches:
        reasons.append("task-object count/connectivity changed")
    return {
        "status": PASS if passed else FAIL,
        "frames": len(candidate),
        "mask_iou_min": round(iou_min, 5),
        "mask_coverage_min": round(coverage_min, 5),
        "extra_mask_fraction_max": round(extra_max, 5),
        "centroid_error_p95_pixels": round(centroid_p95, 4),
        "component_count_mismatch_frames": component_mismatches,
        "missing_centroid_frames": missing_centroids,
        "reason": "; ".join(reasons),
    }


def gate_candidate(root: Path, spec: dict[str, Any], seed: int) -> dict[str, Any]:
    directory = root / "input" / spec["directory"]
    output = root / "output" / spec["directory"] / f"seed_{seed}"
    candidate_path = output / "final.mp4"
    gates: dict[str, dict[str, Any]] = {"contract": contract_gate(candidate_path, spec)}
    if gates["contract"]["status"] == FAIL:
        return {
            "family": spec["family"],
            "variant": spec["variant"],
            "seed": seed,
            "verdict": "REJECT",
            "gates": gates,
        }

    native_frames = int(spec["native_frames"])
    candidate = read_video(candidate_path, native_frames)
    proxy = read_video(directory / "proxy_native.mp4", native_frames)
    masks = read_video(directory / "mask_padded.mp4")[:native_frames, :, :, 0] >= 127
    layout = json.loads((directory / "layout.json").read_text())
    core = np.stack([detector_mask(frame, layout) for frame in proxy])
    gates["immutable_pixels"] = immutable_pixel_gate(candidate, proxy, masks, core)
    gates["editable_appearance"] = editable_appearance_gate(candidate, proxy, masks)
    gates["semantic_state"] = semantic_mask_gate(candidate, proxy, layout)
    verdict = "ACCEPT" if all(gate["status"] == PASS for gate in gates.values()) else "REJECT"
    return {
        "family": spec["family"],
        "variant": spec["variant"],
        "seed": seed,
        "verdict": verdict,
        "gates": gates,
    }


def run(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "input" / "manifest.json").read_text())
    results = []
    for spec in manifest["items"]:
        for seed in manifest["seeds"]:
            try:
                result = gate_candidate(root, spec, int(seed))
            except Exception as exc:
                result = {
                    "family": spec["family"],
                    "variant": spec["variant"],
                    "seed": int(seed),
                    "verdict": "REJECT",
                    "gates": {"runtime": {"status": FAIL, "reason": str(exc)}},
                }
            results.append(result)
            print(
                f"{result['family']}/{result['variant']} seed {result['seed']}: "
                f"{result['verdict']}",
                flush=True,
            )
    verdicts = {
        verdict: sum(item["verdict"] == verdict for item in results)
        for verdict in ("ACCEPT", "REJECT")
    }
    return {
        "schema_version": 1,
        "method": manifest["method"],
        "purpose": "prove masked refinement transferred appearance and nothing else",
        "acceptance_rule": (
            "ACCEPT only when the native video contract, immutable pixels, and "
            "framewise task-state extraction all pass"
        ),
        "thresholds": {
            "outside_p99_max": OUTSIDE_P99_MAX,
            "outside_large_error_fraction_max": OUTSIDE_LARGE_ERROR_FRACTION_MAX,
            "core_p95_max": CORE_P95_MAX,
            "core_large_error_fraction_max": CORE_LARGE_ERROR_FRACTION_MAX,
            "editable_p95_max": EDITABLE_P95_MAX,
            "editable_large_error_fraction_max": EDITABLE_LARGE_ERROR_FRACTION_MAX,
            "mask_iou_min": MASK_IOU_MIN,
            "mask_coverage_min": MASK_COVERAGE_MIN,
            "mask_extra_fraction_max": MASK_EXTRA_FRACTION_MAX,
            "centroid_p95_max_pixels": CENTROID_P95_MAX_PX,
        },
        "summary": {"items": len(results), "verdicts": verdicts},
        "items": results,
    }


def main() -> int:
    args = parse_args()
    report = run(args.root)
    destination = args.root / "quality_gate.json"
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=2))
    print(f"wrote {destination}")
    return int(report["summary"]["verdicts"]["REJECT"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
