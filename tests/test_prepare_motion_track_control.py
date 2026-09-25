"""Synthetic checks for Arm C to LTX motion-track preparation."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_frontier"))

from prepare_motion_track_control import (  # noqa: E402
    age_colour,
    fill_missing,
    render_motion_guide,
    resample_track,
    transform_tracks,
)


def test_resample_track_preserves_endpoints_and_holds() -> None:
    track = np.asarray([[1.0, 2.0], [1.0, 2.0], [9.0, 6.0]])
    result = resample_track(track, 9)
    assert np.allclose(result[0], track[0])
    assert np.allclose(result[-1], track[-1])
    assert np.allclose(result[:4, 0], 1.0)


def test_fill_missing_interpolates_internal_and_edge_values() -> None:
    result = fill_missing([None, np.asarray([2.0, 4.0]), None, np.asarray([6.0, 8.0]), None])
    assert np.allclose(result[0], [2.0, 4.0])
    assert np.allclose(result[2], [4.0, 6.0])
    assert np.allclose(result[-1], [6.0, 8.0])


def test_transform_tracks_applies_registration_then_resize() -> None:
    track = np.asarray([[10.0, 20.0], [20.0, 30.0]])
    homography = np.asarray([[2.0, 0.0, 4.0], [0.0, 2.0, 6.0], [0.0, 0.0, 1.0]])
    result = transform_tracks([track], homography, 50, 100, (200, 100))[0]
    assert np.allclose(result[0], [12.0, 23.0])
    assert np.allclose(result[1], [22.0, 33.0])


def test_official_gradient_has_blue_newest_point_after_channel_swap() -> None:
    assert np.array_equal(age_colour(1.0), [0, 0, 255])
    assert np.array_equal(age_colour(0.0), [255, 0, 0])


def test_render_motion_guide_contains_only_sparse_trail_pixels() -> None:
    track = np.column_stack([np.arange(9) + 10.0, np.repeat(10.0, 9)])
    frames = render_motion_guide([track], 512, 512)
    assert len(frames) == 9
    assert frames[0].shape == (512, 512, 3)
    assert np.count_nonzero(frames[-1]) < 512 * 512 * 0.10
    assert frames[-1].max() > 0
