"""Numeric trajectory diagnostics must reject ambiguity and preserve path order."""

import importlib.util
from pathlib import Path

import cv2
import numpy as np

spec = importlib.util.spec_from_file_location(
    "omni_trajectories",
    Path(__file__).parents[1] / "scripts/eval/measure_omni_trajectories.py",
)
trajectories = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trajectories)


def test_frechet_allows_holds_but_rejects_reverse_or_extra_traversal():
    reference = np.array([[0.0, 0.0], [1.0, 0.0]])
    repeated = np.array([[0.0, 0.0], [0.0, 0.0], [1.0, 0.0], [1.0, 0.0]])
    extra = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 0.0], [1.0, 0.0]])
    assert trajectories.discrete_frechet(reference, repeated) == 0
    assert trajectories.discrete_frechet(reference, reference[::-1]) == 1
    assert trajectories.discrete_frechet(reference, extra) == 1


def test_red_detection_refuses_multiple_candidates_without_target_matching():
    frame = np.full((512, 512, 3), 220, dtype=np.uint8)
    cv2.circle(frame, (128, 256), 13, (0, 0, 240), -1)
    assert np.allclose(trajectories.center(frame, "red_object"), [0.25, 0.5])
    cv2.circle(frame, (384, 256), 13, (0, 0, 240), -1)
    assert trajectories.center(frame, "red_object") is None


def test_outline_detector_does_not_track_filled_targets():
    frame = np.full((512, 512, 3), 220, dtype=np.uint8)
    cv2.rectangle(frame, (343, 215), (425, 297), (0, 220, 0), 2)
    point = trajectories.center(frame, "green_outline")
    assert np.allclose(point, [0.75, 0.5], atol=0.003)
    cv2.rectangle(frame, (343, 215), (425, 297), (0, 220, 0), -1)
    assert trajectories.center(frame, "green_outline") is None


def test_missing_endpoints_and_unverified_crop_are_unresolved():
    source = {"coverage": 1.0, "points": [[0.0, 0.0], [1.0, 0.0]]}
    candidate = {"coverage": 0.98, "points": [[0.0, 0.0], None]}
    assert trajectories.compare_tracks(source, candidate)["status"] == "unresolved"
    wide = np.full((512, 900, 3), 220, dtype=np.uint8)
    assert trajectories.viewport(wide) is None


def test_portrait_reference_and_expected_terminal_absence():
    portrait = np.full((800, 600, 3), 220, dtype=np.uint8)
    assert trajectories.viewport(portrait, 0.75) == (0, 0, 600, 800)
    padded = np.zeros((720, 1280, 3), dtype=np.uint8)
    padded[:, 370:910] = 220
    assert trajectories.viewport(padded, 0.75) == (370, 0, 910, 720)
    path = {"coverage": 0.75, "points": [[0.5, 0.5], [0.5, 0.4], [0.5, 1.0], None]}
    result = trajectories.compare_tracks(path, path, allow_terminal_absence=True)
    assert result["final_center_error"] is None
    assert result["terminal_detection_matches"] is True
    assert result["polyline_frechet_approximation"] == 0


def test_polyline_distance_reduces_unequal_frame_spacing_effect():
    a = trajectories.resample_polyline(np.array([[0.0, 0.0], [0.4, 0.0], [1.0, 0.0]]))
    b = trajectories.resample_polyline(np.array([[0.0, 0.0], [0.7, 0.0], [1.0, 0.0]]))
    assert trajectories.discrete_frechet(a, b) < 0.005
