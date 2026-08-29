"""Synthetic checks for the motion-quality gate.

Every statistic here is a deviation from a truth we hold analytically, so the tests are
built the same way: a hand-written trajectory or angle history whose correct answer is
known by construction, never a fixture whose value was read off a real clip.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import gate_motion as gm  # noqa: E402


def test_path_ratio_is_one_for_a_straight_line() -> None:
    line = [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0], [30.0, 0.0]]
    assert gm.path_ratio(line) == pytest.approx(1.0)


def test_path_ratio_grows_with_detours() -> None:
    """A zig-zag between the same endpoints is strictly more convoluted than the chord."""
    zigzag = [[0.0, 0.0], [10.0, 20.0], [20.0, -20.0], [30.0, 0.0]]
    assert gm.path_ratio(zigzag) > 2.0


def test_path_ratio_frac_collapses_for_a_shortcut() -> None:
    """The O-15 failure: six reflections replaced by the chord between the endpoints."""
    bounces = [[0.0, 0.0], [10.0, 40.0], [20.0, 0.0], [30.0, 40.0], [40.0, 0.0]]
    chord = [[0.0, 0.0], [20.0, 0.0], [40.0, 0.0]]
    assert gm.path_ratio(chord) / gm.path_ratio(bounces) < 0.3


def test_linearity_r2_is_one_at_constant_speed() -> None:
    """Uniform steps are the signature of interpolating between two pinned frames."""
    uniform = [[float(i), 0.0] for i in range(40)]
    assert gm.linearity_r2(uniform) == pytest.approx(1.0, abs=1e-6)


def test_linearity_r2_drops_under_acceleration() -> None:
    """Relational, not absolute: a gravity-like sweep must score well under a ramp."""
    uniform = [[float(i), 0.0] for i in range(40)]
    accelerating = [[float(i * i), 0.0] for i in range(40)]
    assert gm.linearity_r2(accelerating) < gm.linearity_r2(uniform) - 0.3


def test_speed_series_and_resample_preserve_length() -> None:
    pts = [[float(i), float(i)] for i in range(10)]
    speeds = gm.speed_series(pts)
    assert len(speeds) == 9
    assert len(gm.resample(speeds, 25)) == 25


def test_correlate_is_nan_for_a_constant_series() -> None:
    assert math.isnan(gm.correlate(np.ones(10), np.arange(10.0)))


def test_cascade_lead_is_negative_for_a_real_chain() -> None:
    """Each body is knocked over by the one before it, so fall times increase."""
    assert gm.cascade_lead({"1": 10.0, "2": 16.0, "3": 23.0}) == -6.0


def test_cascade_lead_is_positive_when_a_body_anticipates_its_cause() -> None:
    """The observed O-24 failure: domino 2 reaches half-sweep before domino 1."""
    assert gm.cascade_lead({"1": 20.0, "2": 17.0}) == 3.0


def test_cascade_lead_needs_two_bodies() -> None:
    assert gm.cascade_lead({"1": 4.0}) is None


def test_fall_times_ignore_bodies_that_never_move() -> None:
    history = {
        1: np.linspace(0.0, 90.0, 40),
        2: np.zeros(40),
    }
    times = gm.fall_times(history)
    assert "1" in times and "2" not in times


def test_angle_linearity_separates_a_ramp_from_a_gravity_sweep() -> None:
    ramp = {1: np.linspace(0.0, 90.0, 40)}
    t = np.linspace(0.0, 1.0, 40)
    sweep = {1: 90.0 * t**2}
    assert gm.angle_linearity(ramp)["1"] == pytest.approx(1.0, abs=1e-6)
    assert gm.angle_linearity(sweep)["1"] < gm.angle_linearity(ramp)["1"] - 0.3


def test_angle_history_carries_unmeasured_frames_forward() -> None:
    per_frame = [
        [{"index": 1, "angle_deg": 10.0}],
        [{"index": 1, "angle_deg": None}],
        [{"index": 1, "angle_deg": 30.0}],
    ]
    series = gm.angle_history(per_frame, [1])[1]
    assert list(series) == [10.0, 10.0, 30.0]


def test_thresholds_are_frozen_and_documented() -> None:
    """Bars are control-derived; changing one must be a deliberate, reviewed edit."""
    expected = {
        "m1_path_ratio_frac_min",
        "m2_speed_profile_r_min",
        "m3_rigidity_cv_mult_max",
        "m3_rigidity_cv_floor",
        "m4_angle_profile_r_min",
        "m4_fall_time_mae_max",
        "m4_cascade_lead_max",
        "m5_lerp_r2_excess_max",
        "min_track_coverage",
        "min_motion_path_px",
        "min_motion_angle_deg",
    }
    assert set(gm.FROZEN_MOTION_THRESHOLDS) == expected


def test_report_is_json_serialisable_with_non_finite_values() -> None:
    report = gm.MotionReport(candidate="c.mp4", family="O-15")
    report.measurements = {"observed": {"lerp_r2": math.nan, "ratio": math.inf}}
    payload = report.to_dict()
    assert payload["measurements"]["observed"]["lerp_r2"] is None
    assert payload["measurements"]["observed"]["ratio"] is None
