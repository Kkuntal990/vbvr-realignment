from __future__ import annotations

import numpy as np
import pytest

from scripts.dar.controls import (
    combine_control,
    latent_frame_count,
    pack_plucker,
    resample_geometry,
)


def test_latent_frame_count_requires_4n_plus_1() -> None:
    assert latent_frame_count(1) == 1
    assert latent_frame_count(81) == 21
    with pytest.raises(ValueError, match="4n\\+1"):
        latent_frame_count(80)


def test_plucker_pack_matches_videox_fun_order() -> None:
    source = np.arange(5 * 6, dtype=np.float32).reshape(5, 1, 1, 6)
    packed = pack_plucker(source)
    assert packed.shape == (2, 1, 1, 24)
    np.testing.assert_array_equal(packed[0, 0, 0], np.tile(source[0, 0, 0], 4))
    np.testing.assert_array_equal(packed[1, 0, 0], source[1:, 0, 0].reshape(-1))


def test_geometry_uses_vae_anchor_frames() -> None:
    source = np.arange(9 * 9, dtype=np.float32).reshape(9, 1, 1, 9)
    sampled = resample_geometry(source)
    np.testing.assert_array_equal(sampled[:, 0, 0], source[[0, 4, 8], 0, 0])


def test_combined_control_has_33_channels() -> None:
    camera = np.zeros((9, 2, 3, 6), dtype=np.float32)
    geometry = np.ones((9, 2, 3, 9), dtype=np.float32)
    control = combine_control(camera, geometry)
    assert control.shape == (3, 2, 3, 33)
    np.testing.assert_array_equal(control[..., :24], 0)
    np.testing.assert_array_equal(control[..., 24:], 1)
