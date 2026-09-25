from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np


def load_module():
    path = (
        Path(__file__).parents[1] / "scripts" / "natural_frontier" / "prepare_armc_rgb_control.py"
    )
    spec = importlib.util.spec_from_file_location("prepare_armc_rgb_control", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULE = load_module()


def test_monotonic_progress_ignores_subpixel_rest_noise() -> None:
    points = [
        np.asarray([0.0, 0.0]),
        np.asarray([0.2, 0.1]),
        np.asarray([1.2, 0.0]),
        np.asarray([2.2, 0.0]),
    ]
    progress = MODULE.monotonic_progress(points)
    assert progress[1] == 0.0
    assert np.all(np.diff(progress) >= 0.0)
    assert progress[-1] == 1.0


def test_polyline_position_uses_normalized_arc_length() -> None:
    path = np.asarray([[0.0, 0.0], [2.0, 0.0], [2.0, 2.0]])
    assert np.allclose(MODULE.polyline_position(path, 0.25), [1.0, 0.0])
    assert np.allclose(MODULE.polyline_position(path, 0.75), [2.0, 1.0])
