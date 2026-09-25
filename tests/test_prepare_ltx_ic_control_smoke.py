"""Checks for appearance-free LTX IC-LoRA control preparation."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SCRIPT = (
    Path(__file__).parents[1] / "scripts" / "natural_frontier" / "prepare_ltx_ic_control_smoke.py"
)
SPEC = importlib.util.spec_from_file_location("prepare_ltx_ic_control_smoke", SCRIPT)
assert SPEC and SPEC.loader
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


def test_canny_frame_removes_rgb_appearance_and_keeps_geometry() -> None:
    frame = np.full((64, 64, 3), 255, dtype=np.uint8)
    frame[16:48, 20:44] = (20, 80, 220)

    edges = prepare.canny_frame(frame, 30, 100, 1)

    assert edges.shape == frame.shape
    assert np.array_equal(edges[:, :, 0], edges[:, :, 1])
    assert np.array_equal(edges[:, :, 1], edges[:, :, 2])
    assert set(np.unique(edges)).issubset({0, 255})
    assert np.count_nonzero(edges) > 0


@pytest.mark.parametrize(
    ("low", "high", "iterations"),
    [(100, 50, 1), (-1, 50, 1), (10, 260, 1), (10, 50, -1)],
)
def test_canny_frame_rejects_invalid_parameters(low: int, high: int, iterations: int) -> None:
    with pytest.raises(ValueError):
        prepare.canny_frame(np.zeros((8, 8, 3), dtype=np.uint8), low, high, iterations)
