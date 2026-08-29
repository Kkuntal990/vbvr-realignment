"""Motion-quality gate for CCNF candidates.

The CCNF gate stack (``gate_ccnf``) answers *is the outcome readable and the scene
clean*.  It is blind to *how the scene got there*, which is how five rounds of
conditioning refinement shipped clips that pass every gate and look wrong to a human.

This module closes that hole.  Every statistic is reported as a deviation from a truth
we already hold analytically, never as a learned plausibility score:

``expected["path"]``
    the exact geometric polyline the projectile must trace, so path length and path
    shape have an exact reference.
``controls/natural_positive.mp4``
    the composited clip built from the same simulation, so the *timing* (speed profile,
    topple schedule) has an exact reference too.

Three measures gate, the rest are diagnostic:

``M1 path_ratio_frac``
    observed arc length / chord, divided by the same ratio for the analytic path.  A
    model that interpolates between two pinned frames draws the chord and collapses
    this toward the ratio of a straight line.
``M2 speed_profile_r``
    Pearson correlation of the observed per-frame speed against the control's.  A lerp
    moves at constant speed; real dynamics accelerate.
``M5 lerp_r2``
    R^2 of normalised cumulative arc length against uniform time, against the control's
    own value.  Constant speed is the signature of interpolating between two pinned
    frames; the bar is control-derived so a genuinely uniform motion still passes.
``M3 rigidity_cv``
    per-object coefficient of variation of projected area across frames.  A rigid body
    rotating about a contact edge conserves area; a body that is re-drawn every frame
    does not.  This is the "bodies dissolve instead of moving" detector.
``M4 angle_profile_r`` / ``fall_time_mae``
    per-body angle history against the control's, and the cascade schedule against the
    control's.  A body toppling under gravity sweeps its angle on an accelerating curve
    and each body starts after its neighbour lands; a model interpolating between two
    pinned frames ramps every body linearly and in lockstep.  This is the measure that
    would have caught the clips the outcome gates called ACCEPT.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gate_ccnf import (  # noqa: E402
    ItemInputs,
    detect_dominoes,
    expected_path,
    hsv_mask,
    load_inputs,
    measure_dominoes,
    point_to_polyline_distance,
    projectile_min_area,
    read_video,
    track_object,
)

logger = logging.getLogger(__name__)

FROZEN_MOTION_THRESHOLDS: dict[str, float] = {
    # M1 -- observed path is at least this fraction as convoluted as the analytic one.
    "m1_path_ratio_frac_min": 0.60,
    # M2 -- observed speed profile correlates at least this well with the control's.
    "m2_speed_profile_r_min": 0.35,
    # M3 -- worst per-object area CV, as a multiple of the control's own CV.
    "m3_rigidity_cv_mult_max": 2.5,
    # Floor so a control whose CV is ~0 cannot make the multiple infinite.
    "m3_rigidity_cv_floor": 0.06,
    # M4 -- per-body angle history must correlate with the exact control's.
    "m4_angle_profile_r_min": 0.35,
    # M4 -- fall-start times may drift this many frames from the control's, on average.
    "m4_fall_time_mae_max": 12.0,
    # M4 -- a later body may lead its predecessor by at most this many frames.
    "m4_cascade_lead_max": 0.0,
    # M5 -- how much more linear than the exact control the speed may be.  The bar is
    # the control's own value plus this margin, so a family whose true motion IS uniform
    # (a ball on frictionless felt) is not penalised for it.
    "m5_lerp_r2_excess_max": 0.25,
    # Tracking coverage below this makes every number uninterpretable.
    "min_track_coverage": 0.70,
    # A clip whose subject never moves has no motion to judge: report UNMEASURED rather
    # than PASS, so a frozen candidate can never be scored as acceptable by default.
    "min_motion_path_px": 8.0,
    "min_motion_angle_deg": 10.0,
}


@dataclass
class MotionReport:
    """Motion statistics for one clip, with the gate verdict they imply."""

    candidate: str
    family: str
    status: str = "UNMEASURED"
    reasons: list[str] = field(default_factory=list)
    measurements: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "ccnf-motion-gate/v1",
            "candidate": self.candidate,
            "family": self.family,
            "status": self.status,
            "reasons": self.reasons,
            "thresholds": dict(FROZEN_MOTION_THRESHOLDS),
            "measurements": _jsonable(self.measurements),
        }


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.floating, float)):
        return None if not math.isfinite(float(value)) else round(float(value), 5)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    return value


# ---------------------------------------------------------------------------------------
# Trajectory statistics
# ---------------------------------------------------------------------------------------


def polyline_length(points: Sequence[Sequence[float]]) -> float:
    """Total length of a polyline, 0.0 for fewer than two points."""
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 2:
        return 0.0
    return float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())


def path_ratio(points: Sequence[Sequence[float]]) -> float:
    """Arc length divided by start-to-end chord; 1.0 for a straight line."""
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 2:
        return math.nan
    chord = float(np.linalg.norm(pts[-1] - pts[0]))
    if chord < 1e-6:
        return math.inf
    return polyline_length(pts) / chord


def speed_series(points: Sequence[Sequence[float]]) -> np.ndarray:
    """Per-step displacement magnitude."""
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 2:
        return np.zeros(0)
    return np.linalg.norm(np.diff(pts, axis=0), axis=1)


def resample(series: np.ndarray, n: int) -> np.ndarray:
    """Linearly resample a 1-D series onto ``n`` samples."""
    if len(series) == 0 or n <= 0:
        return np.zeros(n)
    if len(series) == 1:
        return np.repeat(series, n)
    src = np.linspace(0.0, 1.0, len(series))
    dst = np.linspace(0.0, 1.0, n)
    return np.interp(dst, src, series)


def correlate(a: np.ndarray, b: np.ndarray) -> float:
    """Pearson correlation of two equal-length series; nan when either is constant."""
    if len(a) != len(b) or len(a) < 3:
        return math.nan
    if float(np.std(a)) < 1e-9 or float(np.std(b)) < 1e-9:
        return math.nan
    return float(np.corrcoef(a, b)[0, 1])


def linearity_r2(points: Sequence[Sequence[float]]) -> float:
    """R^2 of normalised cumulative arc length against uniform time.

    A clip whose object moves at constant speed -- the signature of interpolating
    between two pinned frames -- scores ~1.0.
    """
    speeds = speed_series(points)
    if len(speeds) < 3 or speeds.sum() < 1e-6:
        return math.nan
    s = np.concatenate([[0.0], np.cumsum(speeds)])
    s = s / s[-1]
    t = np.linspace(0.0, 1.0, len(s))
    resid = float(((s - t) ** 2).sum())
    total = float(((s - s.mean()) ** 2).sum())
    return 1.0 - resid / total if total > 1e-12 else math.nan


def track_points(track: Sequence[dict[str, Any] | None]) -> tuple[np.ndarray, float]:
    """Centroids of the frames where the object was found, plus tracking coverage."""
    pts = [t["centroid"] for t in track if t is not None]
    coverage = len(pts) / len(track) if track else 0.0
    return np.asarray(pts, dtype=np.float64), coverage


# ---------------------------------------------------------------------------------------
# Per-family measurement
# ---------------------------------------------------------------------------------------


def measure_projectile(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> dict[str, Any]:
    """Trajectory statistics for a family whose answer is carried by one moving object."""
    projectile = next((o for o in inputs.objects if o.get("role") == "projectile"), None)
    if projectile is None:
        return {"kind": "projectile", "error": "no projectile object declared"}
    track = track_object(
        frames,
        projectile,
        inputs.family,
        abstract,
        projectile_min_area(frames[0], projectile, inputs.family, abstract),
    )
    pts, coverage = track_points(track)
    analytic = expected_path(inputs)
    out: dict[str, Any] = {
        "kind": "projectile",
        "object": projectile.get("name"),
        "track_coverage": coverage,
        "n_tracked": int(len(pts)),
        "observed_path_len_px": polyline_length(pts),
        "observed_path_ratio": path_ratio(pts),
        "analytic_path_len_px": polyline_length(analytic),
        "analytic_path_ratio": path_ratio(analytic),
        "lerp_r2": linearity_r2(pts),
    }
    obs_r, exp_r = out["observed_path_ratio"], out["analytic_path_ratio"]
    if all(isinstance(v, float) and math.isfinite(v) and v > 1e-6 for v in (obs_r, exp_r)):
        out["path_ratio_frac"] = obs_r / exp_r
    if len(pts) and analytic:
        devs = [point_to_polyline_distance(p, analytic) for p in pts]
        out["max_path_dev_px"] = float(np.max(devs))
        out["mean_path_dev_px"] = float(np.mean(devs))
    out["_points"] = pts
    return out


def measure_rigid_bodies(frames: np.ndarray, inputs: ItemInputs, abstract: bool) -> dict[str, Any]:
    """Area-conservation statistics for a family of rigid bodies that topple."""
    dominoes, _mask, ranges, _method = detect_dominoes(frames[0], inputs, abstract)
    if not dominoes:
        return {"kind": "rigid", "error": "no rigid bodies detected in frame 0"}
    min_area = max(64, int(0.00015 * frames.shape[1] * frames.shape[2]))
    per_frame: list[list[dict[str, Any]]] = []
    for frame in frames:
        mask = hsv_mask(frame, ranges)
        per_frame.append(measure_dominoes(mask, dominoes, min_area))
    series: dict[int, list[float]] = {d["index"]: [] for d in dominoes}
    angles: dict[int, list[float]] = {d["index"]: [] for d in dominoes}
    for measures in per_frame:
        for m in measures:
            if not m.get("merged") and m.get("area"):
                series[m["index"]].append(float(m["area"]))
            if m.get("angle_deg") is not None:
                angles[m["index"]].append(float(m["angle_deg"]))
    cvs: dict[str, float] = {}
    for idx, areas in series.items():
        if len(areas) >= 5:
            arr = np.asarray(areas, dtype=np.float64)
            mean = float(arr.mean())
            if mean > 1e-6:
                cvs[str(idx)] = float(arr.std() / mean)
    history = angle_history(per_frame, [d["index"] for d in dominoes])
    out: dict[str, Any] = {
        "kind": "rigid",
        "n_bodies": len(dominoes),
        "area_cv_per_body": cvs,
        "measured_bodies": len(cvs),
        "angle_span_deg": {
            str(i): (max(a) - min(a)) if len(a) >= 2 else 0.0 for i, a in angles.items()
        },
        "fall_times": fall_times(history),
        "angle_lerp_r2": angle_linearity(history),
    }
    if cvs:
        out["rigidity_cv"] = max(cvs.values())
        out["rigidity_cv_median"] = float(np.median(list(cvs.values())))
    out["_angles"] = history
    return out


def angle_history(
    per_frame: Sequence[Sequence[dict[str, Any]]], indices: Sequence[int]
) -> dict[int, np.ndarray]:
    """Per-body angle against frame index, with unmeasured frames carried forward.

    A body is only measurable while its colour blob is isolated; holding the last known
    angle keeps every body's series the same length as the clip, which is what makes two
    clips comparable frame by frame.
    """
    out: dict[int, np.ndarray] = {}
    for idx in indices:
        series: list[float] = []
        last = 0.0
        for measures in per_frame:
            m = next((x for x in measures if x["index"] == idx), None)
            if m is not None and m.get("angle_deg") is not None:
                last = float(m["angle_deg"])
            series.append(last)
        out[idx] = np.asarray(series, dtype=np.float64)
    return out


def fall_times(history: dict[int, np.ndarray]) -> dict[str, float]:
    """Frame at which each body first passes half of its own total angle sweep."""
    times: dict[str, float] = {}
    for idx, series in history.items():
        span = float(series.max() - series.min())
        if span < 10.0 or len(series) < 3:
            continue
        half = series.min() + span / 2.0
        hit = np.flatnonzero(series >= half)
        if len(hit):
            times[str(idx)] = float(hit[0])
    return times


def cascade_lead(times: dict[str, float]) -> float | None:
    """Frames by which the worst body anticipates its predecessor.

    In a chain each body is knocked over by the one before it, so fall times must be
    non-decreasing in index.  A model that tips every body at once -- or tips the second
    one first -- returns a positive lead, which no physical cascade can produce.
    """
    ordered = [times[k] for k in sorted(times, key=int)]
    if len(ordered) < 2:
        return None
    return float(max(prev - cur for prev, cur in zip(ordered, ordered[1:])))


def angle_linearity(history: dict[int, np.ndarray]) -> dict[str, float]:
    """R^2 of each body's angle against uniform time over its own fall window.

    Gravity gives an accelerating sweep; interpolation gives a straight ramp and ~1.0.
    """
    out: dict[str, float] = {}
    for idx, series in history.items():
        span = float(series.max() - series.min())
        if span < 10.0:
            continue
        moving = np.flatnonzero(np.abs(np.diff(series)) > 1e-6)
        if len(moving) < 4:
            continue
        window = series[moving[0] : moving[-1] + 2]
        if len(window) < 4 or float(window.std()) < 1e-9:
            continue
        t = np.linspace(0.0, 1.0, len(window))
        norm = (window - window.min()) / max(window.max() - window.min(), 1e-9)
        resid = float(((norm - t) ** 2).sum())
        total = float(((norm - norm.mean()) ** 2).sum())
        if total > 1e-12:
            out[str(idx)] = 1.0 - resid / total
    return out


def measure_clip(video: Path, inputs: ItemInputs, abstract: bool = False) -> dict[str, Any]:
    """All motion statistics for one clip, dispatched on the family's answer carrier."""
    frames = np.asarray(read_video(Path(video)))
    has_projectile = any(o.get("role") == "projectile" for o in inputs.objects)
    multi_body = sum(1 for o in inputs.objects if o.get("role") in {"projectile", "target"}) > 2
    if multi_body:
        return measure_rigid_bodies(frames, inputs, abstract)
    if has_projectile:
        return measure_projectile(frames, inputs, abstract)
    return {"kind": "unsupported", "error": f"no motion measure for family {inputs.family}"}


# ---------------------------------------------------------------------------------------
# Gate
# ---------------------------------------------------------------------------------------


def gate_motion(
    candidate: Path, input_dir: Path, abstract: bool = False, control: Path | None = None
) -> MotionReport:
    """Measure ``candidate`` against the analytic path and the exact composited control."""
    inputs = load_inputs(input_dir)
    if control is None:
        default = input_dir / "controls" / "natural_positive.mp4"
        control = default if default.exists() else None
    obs = measure_clip(candidate, inputs, abstract)
    ref = measure_clip(control, inputs, abstract) if control is not None else {}
    report = MotionReport(candidate=str(candidate), family=inputs.family)
    report.measurements = {
        "observed": {k: v for k, v in obs.items() if not k.startswith("_")},
        "control": {k: v for k, v in ref.items() if not k.startswith("_")},
        "control_path": str(control or ""),
    }
    t = FROZEN_MOTION_THRESHOLDS
    reasons: list[str] = []

    if obs.get("error"):
        report.status = "UNMEASURED"
        report.reasons = [obs["error"]]
        return report

    if obs["kind"] == "projectile":
        coverage = float(obs.get("track_coverage", 0.0))
        if coverage < t["min_track_coverage"]:
            report.status = "UNMEASURED"
            report.reasons = [f"track coverage {coverage:.2f} below {t['min_track_coverage']}"]
            return report
        if float(obs.get("observed_path_len_px") or 0.0) < t["min_motion_path_px"]:
            report.status = "UNMEASURED"
            report.reasons = ["subject never moves: no motion to judge"]
            return report
        frac = obs.get("path_ratio_frac")
        if frac is not None and frac < t["m1_path_ratio_frac_min"]:
            reasons.append(
                f"M1 path shortcut: observed path is {frac:.2f}x as convoluted as the "
                f"analytic one (bar {t['m1_path_ratio_frac_min']})"
            )
        obs_speed = speed_series(obs.get("_points", np.zeros((0, 2))))
        ref_speed = speed_series(ref.get("_points", np.zeros((0, 2))))
        if len(obs_speed) >= 3 and len(ref_speed) >= 3:
            n = min(len(obs_speed), len(ref_speed))
            r = correlate(resample(obs_speed, n), resample(ref_speed, n))
            report.measurements["speed_profile_r"] = r
            if math.isfinite(r) and r < t["m2_speed_profile_r_min"]:
                reasons.append(
                    f"M2 speed profile uncorrelated with the exact control: r={r:.2f} "
                    f"(bar {t['m2_speed_profile_r_min']})"
                )
        obs_lerp, ref_lerp = obs.get("lerp_r2"), ref.get("lerp_r2")
        if all(isinstance(v, float) and math.isfinite(v) for v in (obs_lerp, ref_lerp)):
            bar = ref_lerp + t["m5_lerp_r2_excess_max"]
            report.measurements["lerp_r2_bar"] = bar
            if obs_lerp > bar:
                reasons.append(
                    f"M5 constant speed: arc-length linearity {obs_lerp:.2f} against the "
                    f"exact control's {ref_lerp:.2f} (bar {bar:.2f}) -- the object moves "
                    f"at a uniform rate instead of accelerating"
                )
    elif obs["kind"] == "rigid":
        spans = [float(v) for v in obs.get("angle_span_deg", {}).values()]
        if not spans or max(spans) < t["min_motion_angle_deg"]:
            report.status = "UNMEASURED"
            report.reasons = ["no body rotates: no motion to judge"]
            return report
        cv = obs.get("rigidity_cv")
        ref_cv = max(float(ref.get("rigidity_cv") or 0.0), t["m3_rigidity_cv_floor"])
        if cv is not None:
            mult = cv / ref_cv
            report.measurements["rigidity_cv_mult"] = mult
            if mult > t["m3_rigidity_cv_mult_max"]:
                reasons.append(
                    f"M3 bodies not rigid: worst area CV {cv:.3f} is {mult:.1f}x the "
                    f"control's {ref_cv:.3f} (bar {t['m3_rigidity_cv_mult_max']}x)"
                )
        obs_ang, ref_ang = obs.get("_angles", {}), ref.get("_angles", {})
        shared = sorted(set(obs_ang) & set(ref_ang))
        if shared:
            a = np.concatenate([obs_ang[i] for i in shared])
            b = np.concatenate([resample(ref_ang[i], len(obs_ang[i])) for i in shared])
            r = correlate(a, b)
            report.measurements["angle_profile_r"] = r
            if math.isfinite(r) and r < t["m4_angle_profile_r_min"]:
                reasons.append(
                    f"M4 topple profile uncorrelated with the exact control: r={r:.2f} "
                    f"(bar {t['m4_angle_profile_r_min']})"
                )
        obs_ft, ref_ft = obs.get("fall_times", {}), ref.get("fall_times", {})
        common = sorted(set(obs_ft) & set(ref_ft))
        if len(common) >= 2:
            scale = len(next(iter(obs_ang.values()))) / max(len(next(iter(ref_ang.values()))), 1)
            mae = float(np.mean([abs(obs_ft[k] - ref_ft[k] * scale) for k in common]))
            report.measurements["fall_time_mae"] = mae
            report.measurements["fall_time_bodies"] = len(common)
            if mae > t["m4_fall_time_mae_max"]:
                reasons.append(
                    f"M4 cascade schedule off by {mae:.1f} frames on average across "
                    f"{len(common)} bodies (bar {t['m4_fall_time_mae_max']})"
                )
        lead = cascade_lead(obs.get("fall_times", {}))
        if lead is not None:
            report.measurements["cascade_lead_frames"] = lead
            if lead > t["m4_cascade_lead_max"]:
                reasons.append(
                    f"M4 no cascade: a body topples {lead:.0f} frames BEFORE the one that "
                    f"is meant to knock it over (bar {t['m4_cascade_lead_max']})"
                )

    report.reasons = reasons
    report.status = "FAIL" if reasons else "PASS"
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--control", type=Path, default=None)
    parser.add_argument("--abstract", action="store_true")
    parser.add_argument("--report", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    report = gate_motion(args.candidate, args.input_dir, args.abstract, args.control)
    payload = report.to_dict()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(payload, indent=2))
    print(json.dumps(payload, indent=2))
    return 0 if report.status != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
