"""Known-good and known-bad checks for the natural-domain construction gate."""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "themes"))

import gate_natural_transfer as gate  # noqa: E402


def moving_red_clip(frames: int = 12, size: int = 128, radius: int = 6) -> np.ndarray:
    """Return an abstract clip with one compact red target moving horizontally."""
    clip = np.full((frames, size, size, 3), 235, dtype=np.uint8)
    for index in range(frames):
        x = 18 + round(index * 72 / (frames - 1))
        cv2.circle(clip[index], (x, 64), radius, (0, 0, 220), -1)
    return clip


def natural_red_clip(control: np.ndarray) -> np.ndarray:
    """Put the controlled target over a static, non-abstract textured plate."""
    height, width = control.shape[1:3]
    yy, xx = np.mgrid[:height, :width]
    plate = np.empty((height, width, 3), dtype=np.uint8)
    plate[..., 0] = 70 + (xx % 9)
    plate[..., 1] = 105 + (yy % 11)
    plate[..., 2] = 118 + ((xx + yy) % 7)
    clip = np.repeat(plate[None], len(control), axis=0)
    profile = gate.FAMILY_PROFILES["O-32"]
    analysis = gate.analyze_control(control, profile)
    for frame, target in zip(clip, analysis.targets):
        assert target is not None
        x, y = np.rint(target.centroid).astype(int)
        cv2.circle(frame, (x, y), 6, (0, 0, 220), -1)
    return clip


def test_motion_tube_is_localized_and_covers_the_controlled_path() -> None:
    control = moving_red_clip()
    tube = gate.expected_motion_tube(control, dilate_frac=0.0)
    assert tube[64, 18]
    assert tube[64, 90]
    assert 0.01 < tube.mean() < 0.20


def test_static_background_passes() -> None:
    control = moving_red_clip()
    candidate = natural_red_clip(control)
    reading = gate.measure_background(candidate, gate.expected_motion_tube(control))
    assert reading["status"] == gate.PASS
    assert reading["max_unexpected_component_pixels"] == 0


def test_large_unexpected_background_object_fails() -> None:
    control = moving_red_clip()
    candidate = natural_red_clip(control)
    candidate[len(candidate) // 2, 10:55, 75:120] = (250, 30, 250)
    reading = gate.measure_background(candidate, gate.expected_motion_tube(control))
    assert reading["status"] == gate.FAIL
    assert reading["max_unexpected_component_pixels"] > gate.BACKGROUND_COMPONENT_MAX_PIXELS


def test_find_target_resolves_red_object_near_expected_position() -> None:
    frame = moving_red_clip(frames=2)[0]
    target = gate.find_target(frame, "red_compact", expected_xy=(18, 64))
    assert target is not None
    np.testing.assert_allclose(target.centroid, (18, 64), atol=0.5)


def test_reference_layout_shift_is_rejected_before_video_scoring() -> None:
    control = moving_red_clip()
    profile = gate.FAMILY_PROFILES["O-32"]
    analysis = gate.analyze_control(control, profile)
    candidate = natural_red_clip(control)
    reference = candidate[0].copy()
    reference[55:74, 9:28] = (70, 105, 118)
    cv2.circle(reference, (48, 64), 6, (0, 0, 220), -1)
    reading = gate.measure_rigid_target(candidate, reference, analysis, profile)
    assert reading["status"] == gate.FAIL
    assert reading["stage"] == "reference_layout"


def test_rigid_target_with_preserved_path_and_identity_passes() -> None:
    control = moving_red_clip()
    profile = gate.FAMILY_PROFILES["O-32"]
    analysis = gate.analyze_control(control, profile)
    candidate = natural_red_clip(control)
    reading = gate.measure_rigid_target(candidate, candidate[0], analysis, profile)
    assert reading["status"] == gate.PASS
    assert reading["coverage"] == 1.0


def test_colour_change_is_rejected_as_identity_loss() -> None:
    control = moving_red_clip()
    profile = gate.FAMILY_PROFILES["O-32"]
    analysis = gate.analyze_control(control, profile)
    candidate = natural_red_clip(control)
    for index in range(len(candidate) // 2, len(candidate)):
        target = analysis.targets[index]
        assert target is not None
        candidate[index][target.mask] = (220, 40, 20)
    reading = gate.measure_rigid_target(candidate, candidate[0], analysis, profile)
    assert reading["status"] == gate.FAIL
    assert reading["coverage"] < gate.TARGET_MIN_COVERAGE


def test_verdict_is_fail_closed() -> None:
    assert gate.combine_statuses([{"status": gate.PASS}]) == "ACCEPT"
    assert gate.combine_statuses([{"status": gate.PASS}, {"status": gate.UNMEASURABLE}]) == (
        "REVIEW"
    )
    assert gate.combine_statuses([{"status": gate.UNMEASURABLE}, {"status": gate.FAIL}]) == (
        "REJECT"
    )
