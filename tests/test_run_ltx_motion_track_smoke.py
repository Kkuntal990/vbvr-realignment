"""Validation tests for the LTX motion-track smoke runner."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_frontier"))

from run_ltx_motion_track_smoke import (  # noqa: E402
    validate_attention_strength,
    validate_control_strengths,
    validate_vae_tiles,
)


def test_validate_control_strengths_retains_order_and_deduplicates() -> None:
    assert validate_control_strengths([1.0, 0.7, 1.0]) == [1.0, 0.7]


@pytest.mark.parametrize("value", [0.0, -0.1, 1.1])
def test_validate_control_strengths_rejects_invalid_values(value: float) -> None:
    with pytest.raises(ValueError):
        validate_control_strengths([value])


@pytest.mark.parametrize("value", [0.0, 0.5, 1.0])
def test_validate_attention_strength_accepts_unit_interval(value: float) -> None:
    assert validate_attention_strength(value) == value


@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_validate_attention_strength_rejects_values_outside_unit_interval(value: float) -> None:
    with pytest.raises(ValueError):
        validate_attention_strength(value)


def test_validate_vae_tiles_accepts_known_working_configuration() -> None:
    validate_vae_tiles(384, 64, 32, 8)
