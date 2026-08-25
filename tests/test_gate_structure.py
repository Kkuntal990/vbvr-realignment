"""Tests for the structure-and-identity gate and its corruption battery."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "themes"))

import gate_structure as gate  # noqa: E402
import make_corruptions as corrupt  # noqa: E402


def moving_clip(frames: int = 8, size: int = 64, box: int = 8) -> np.ndarray:
    """Return a synthetic clip: a static background with one bright box tracking across."""
    clip = np.zeros((frames, size, size, 3), dtype=np.float32)
    clip[:, :, :, 0] = 40.0
    clip[:, :, :, 1] = 90.0
    clip[:, :, :, 2] = 140.0
    for index in range(frames):
        left = 4 + index * ((size - box - 8) // max(1, frames - 1))
        clip[index, 20 : 20 + box, left : left + box] = np.array([220.0, 30.0, 30.0])
    return clip


def test_travel_tube_covers_the_object_and_not_the_whole_frame() -> None:
    clip = moving_clip()
    tube = gate.travel_tube(clip, dilate_frac=0.0)
    assert tube.any()
    assert tube.mean() < 0.5
    assert tube[24, 6]


def test_temporal_drift_is_zero_on_a_frozen_background() -> None:
    clip = moving_clip()
    outside = ~gate.travel_tube(clip)
    assert gate.temporal_drift(clip, outside) == 0.0


def test_temporal_drift_rises_when_the_background_ramps() -> None:
    clip = moving_clip()
    outside = ~gate.travel_tube(clip)
    ramped = clip.copy()
    for index in range(clip.shape[0]):
        ramped[index][outside] += 20.0 * index / (clip.shape[0] - 1)
    assert gate.temporal_drift(ramped, outside) > 2.0


def test_masked_ssim_is_one_for_identical_frames() -> None:
    clip = moving_clip()
    mask = np.ones(clip.shape[1:3], dtype=bool)
    assert gate.masked_ssim(clip[0], clip[0], mask) > 0.999


def test_masked_ssim_falls_when_structure_is_destroyed() -> None:
    clip = moving_clip()
    mask = np.ones(clip.shape[1:3], dtype=bool)
    noisy = clip[0] + np.random.default_rng(0).normal(0, 40, clip[0].shape).astype(np.float32)
    assert gate.masked_ssim(clip[0], noisy, mask) < 0.9


def test_colour_descriptor_reports_saturation_collapse() -> None:
    saturated = np.array([[220.0, 30.0, 30.0]] * 32, dtype=np.float32)
    grey = np.full((32, 3), 93.3, dtype=np.float32)
    assert gate.colour_descriptor(saturated)[3] > 150.0
    assert gate.colour_descriptor(grey)[3] < 1.0


def test_colour_descriptor_separates_grey_from_colour_at_equal_mean() -> None:
    """The corruption this gate exists for preserves the mean, so the mean cannot be all."""
    coloured = np.array([[180.0, 90.0, 30.0]] * 16, dtype=np.float32)
    grey = np.full((16, 3), 100.0, dtype=np.float32)
    assert abs(coloured.mean() - grey.mean()) < 1.0
    assert abs(gate.colour_descriptor(coloured)[3] - gate.colour_descriptor(grey)[3]) > 100.0


def test_identity_drift_is_small_for_a_constant_object() -> None:
    clip = moving_clip()
    masks = gate.agent_masks(clip)
    drift, samples = gate.identity_drift(clip, masks)
    assert samples >= 3
    assert drift < 1.0


def test_identity_drift_rises_when_the_object_greys_out() -> None:
    clip = moving_clip()
    masks = gate.agent_masks(clip)
    smeared = clip.copy()
    for index in range(clip.shape[0]):
        mask = masks[index]
        blend = 0.9 * index / (clip.shape[0] - 1)
        patch = smeared[index][mask]
        smeared[index][mask] = patch * (1 - blend) + patch.mean(axis=1, keepdims=True) * blend
    baseline, _ = gate.identity_drift(clip, masks)
    drifted, _ = gate.identity_drift(smeared, masks)
    assert drifted > baseline * gate.IDENTITY_RATIO_BAR


def test_agent_masks_track_the_moving_object() -> None:
    clip = moving_clip()
    masks = gate.agent_masks(clip)
    assert masks.shape == clip.shape[:3]
    assert all(int(mask.sum()) >= gate.MIN_OBJECT_PIXELS for mask in masks)


def test_every_corruption_declares_an_expected_verdict() -> None:
    """A corruption nobody asserts against is a clip that quietly proves nothing."""
    for kind in corrupt.CORRUPTIONS:
        assert kind in corrupt.EXPECTED, kind
        assert corrupt.EXPECTED[kind]


def test_expected_verdicts_are_verdicts_the_gate_can_emit() -> None:
    emitted = {
        "OK",
        "BACKGROUND_DRIFT",
        "BACKGROUND_MISMATCH",
        "BACKGROUND_RECOLOUR",
        "IDENTITY_DRIFT",
        "UNMEASURABLE",
    }
    for expectations in corrupt.EXPECTED.values():
        for verdict in expectations.values():
            assert verdict in emitted, verdict


def test_corruption_and_gate_agree_on_what_counts_as_moving() -> None:
    """A shared threshold is the only reason the corruption lands where the gate looks."""
    assert corrupt.MOVING_PIXEL_DELTA == gate.MOVING_PIXEL_DELTA
