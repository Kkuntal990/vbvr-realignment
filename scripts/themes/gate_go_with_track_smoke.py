#!/usr/bin/env python3
"""Fail-closed checks for the four-item Go-with-the-Track smoke test.

The abstract model input supplies the only permitted motion.  The natural reference
supplies appearance.  This report checks the browser/temporal contract, reference
anchoring, unexpected motion outside the VBVR motion tube, optical-flow agreement with
the requested point tracks, and the existing family semantic adapter where available.
Families without a semantic adapter remain REVIEW, never ACCEPT.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from gate_natural_transfer import (
    FAIL,
    FAMILY_PROFILES,
    PASS,
    UNMEASURABLE,
    FamilyProfile,
    analyze_control,
    anchor_gate,
    combine_statuses,
    measure_background,
    measure_rigid_target,
    probe_video,
    read_video,
    sample_indices,
)

EXPECTED_FRAMES = 49
EXPECTED_WIDTH = 832
EXPECTED_HEIGHT = 480
EXPECTED_FPS = "15/1"
TRACK_EPE_MEDIAN_MAX = 5.0
TRACK_DIRECTION_COSINE_MIN = 0.45
STATIC_FLOW_MEDIAN_MAX = 2.5


def contract_gate(candidate: Path) -> dict[str, Any]:
    """Check the exact upstream 480p inference contract."""
    if not candidate.is_file():
        return {"status": FAIL, "reason": "generated candidate is missing"}
    stream = probe_video(candidate)
    expected = {
        "codec_name": "h264",
        "width": str(EXPECTED_WIDTH),
        "height": str(EXPECTED_HEIGHT),
        "pix_fmt": "yuv420p",
        "avg_frame_rate": EXPECTED_FPS,
        "nb_read_frames": str(EXPECTED_FRAMES),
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
        "reason": "" if not mismatches else "candidate violates the 49-frame 480p contract",
    }


def _sample_flow(flow: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Nearest-neighbour sample a dense optical-flow field at x/y locations."""
    x = np.clip(np.rint(xy[:, 0]).astype(int), 0, flow.shape[1] - 1)
    y = np.clip(np.rint(xy[:, 1]).astype(int), 0, flow.shape[0] - 1)
    return flow[y, x]


def track_flow_gate(candidate: np.ndarray, track_path: Path) -> dict[str, Any]:
    """Re-extract motion and compare it with the requested dense point tracks."""
    payload = np.load(track_path, allow_pickle=True).item()
    uvz = np.asarray(payload["uvz"], dtype=np.float32)
    visible = np.asarray(payload["vis"], dtype=bool)
    frame_count = min(len(candidate), len(uvz))
    if frame_count < 2:
        return {"status": FAIL, "reason": "too few frames for track comparison"}

    pair_indices = sample_indices(frame_count - 1, 12)
    moving_epe: list[np.ndarray] = []
    moving_cosine: list[np.ndarray] = []
    static_magnitude: list[np.ndarray] = []
    measured_points = 0
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    for index in pair_indices:
        left = cv2.cvtColor(candidate[index], cv2.COLOR_BGR2GRAY)
        right = cv2.cvtColor(candidate[index + 1], cv2.COLOR_BGR2GRAY)
        flow = dis.calc(left, right, None)
        valid = visible[index] & visible[index + 1]
        chosen = np.flatnonzero(valid)
        if len(chosen) > 3000:
            chosen = chosen[np.linspace(0, len(chosen) - 1, 3000).round().astype(int)]
        if not len(chosen):
            continue
        requested = uvz[index + 1, chosen, :2] - uvz[index, chosen, :2]
        observed = _sample_flow(flow, uvz[index, chosen, :2])
        requested_norm = np.linalg.norm(requested, axis=1)
        observed_norm = np.linalg.norm(observed, axis=1)
        moving = requested_norm >= 0.75
        static = requested_norm < 0.25
        if moving.any():
            error = np.linalg.norm(observed[moving] - requested[moving], axis=1)
            cosine = np.sum(observed[moving] * requested[moving], axis=1) / np.maximum(
                1e-6, observed_norm[moving] * requested_norm[moving]
            )
            moving_epe.append(error)
            moving_cosine.append(cosine)
        if static.any():
            static_magnitude.append(observed_norm[static])
        measured_points += len(chosen)

    if not moving_epe or not static_magnitude:
        return {
            "status": UNMEASURABLE,
            "reason": "insufficient moving or static tracks for optical-flow comparison",
        }
    epe = np.concatenate(moving_epe)
    cosine = np.concatenate(moving_cosine)
    static_flow = np.concatenate(static_magnitude)
    median_epe = float(np.median(epe))
    median_cosine = float(np.median(cosine))
    median_static = float(np.median(static_flow))
    passed = (
        median_epe <= TRACK_EPE_MEDIAN_MAX
        and median_cosine >= TRACK_DIRECTION_COSINE_MIN
        and median_static <= STATIC_FLOW_MEDIAN_MAX
    )
    reasons = []
    if median_epe > TRACK_EPE_MEDIAN_MAX:
        reasons.append("moving tracks miss requested displacement")
    if median_cosine < TRACK_DIRECTION_COSINE_MIN:
        reasons.append("moving tracks disagree in direction")
    if median_static > STATIC_FLOW_MEDIAN_MAX:
        reasons.append("nominally static tracks drift")
    return {
        "status": PASS if passed else FAIL,
        "sampled_frame_pairs": len(pair_indices),
        "sampled_track_points": measured_points,
        "moving_track_samples": int(len(epe)),
        "moving_epe_median_pixels": round(median_epe, 4),
        "moving_epe_p90_pixels": round(float(np.percentile(epe, 90)), 4),
        "moving_direction_cosine_median": round(median_cosine, 4),
        "static_flow_median_pixels": round(median_static, 4),
        "reason": "; ".join(reasons),
    }


def gate_item(root: Path, spec: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one generated item against its matched inputs."""
    directory = root / "input" / spec["directory"]
    candidate_path = root / "output" / f"{spec['directory']}.mp4"
    contract = contract_gate(candidate_path)
    if contract["status"] == FAIL:
        return {
            "family": spec["family"],
            "variant": spec["variant"],
            "directory": spec["directory"],
            "verdict": "REJECT",
            "gates": {"contract": contract},
        }

    candidate = read_video(candidate_path)
    control = read_video(directory / "video.mp4")
    reference = cv2.imread(str(directory / "ref" / "0.png"), cv2.IMREAD_COLOR)
    if reference is None:
        raise RuntimeError(f"failed to read reference for {spec['directory']}")
    family = str(spec["family"])
    profile = FAMILY_PROFILES.get(
        family, FamilyProfile(True, None, "family-specific semantic adapter is missing")
    )
    analysis = analyze_control(control, profile)
    gates: dict[str, dict[str, Any]] = {
        "contract": contract,
        "first_frame_anchor": anchor_gate(candidate[0], reference),
        "track_motion": track_flow_gate(candidate, directory / "track.npy"),
    }
    gates["unexpected_background"] = (
        measure_background(candidate, analysis.tube)
        if profile.static_camera
        else {
            "status": UNMEASURABLE,
            "reason": "global camera motion is required by this family",
        }
    )
    gates["semantic_state"] = (
        measure_rigid_target(candidate, reference, analysis, profile)
        if profile.target_kind is not None
        else {"status": UNMEASURABLE, "reason": profile.semantic_note}
    )
    return {
        "family": family,
        "variant": spec["variant"],
        "directory": spec["directory"],
        "verdict": combine_statuses(gates.values()),
        "gates": gates,
    }


def run(root: Path) -> dict[str, Any]:
    """Run all manifest items and return a serializable audit report."""
    manifest = json.loads((root / "input" / "smoke_manifest.json").read_text())
    results = []
    for spec in manifest["items"]:
        try:
            result = gate_item(root, spec)
        except Exception as exc:
            result = {
                "family": spec["family"],
                "variant": spec["variant"],
                "directory": spec["directory"],
                "verdict": "REJECT",
                "gates": {"runtime": {"status": FAIL, "reason": str(exc)}},
            }
        results.append(result)
        print(f"{result['directory']}: {result['verdict']}", flush=True)
    counts = {
        verdict: sum(item["verdict"] == verdict for item in results)
        for verdict in ("ACCEPT", "REVIEW", "REJECT")
    }
    return {
        "schema_version": 1,
        "method": "Eyeline-Labs/Go-with-the-Track 480P",
        "purpose": "verify that naturalization preserves the matched VBVR task",
        "acceptance_rule": (
            "any measured failure rejects; missing family semantics require REVIEW; "
            "only fully measured clips can be ACCEPT"
        ),
        "thresholds": {
            "track_epe_median_max_pixels": TRACK_EPE_MEDIAN_MAX,
            "track_direction_cosine_min": TRACK_DIRECTION_COSINE_MIN,
            "static_flow_median_max_pixels": STATIC_FLOW_MEDIAN_MAX,
        },
        "summary": {"items": len(results), "verdicts": counts},
        "items": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/go-with-track-smoke"))
    args = parser.parse_args()
    report = run(args.root)
    destination = args.root / "quality_gate.json"
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=2))
    print(f"wrote {destination}")
    return int(report["summary"]["verdicts"]["REJECT"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
