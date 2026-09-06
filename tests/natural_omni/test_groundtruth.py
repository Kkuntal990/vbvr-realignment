"""Task-control regressions and diagnostic rejection of intermediate errors."""

import cv2
import numpy as np

from scripts.natural_omni.groundtruth_state import extract_labels
from scripts.natural_omni.groundtruth_validate import frame_passes, measure


def test_path_ring_does_not_overwrite_start_marker():
    image = np.full((1024, 1024, 3), 255, np.uint8)
    cv2.circle(image, (34, 375), 15, (255, 200, 0), -1)
    cv2.circle(image, (34, 375), 12, (50, 200, 50), -1)
    labels = extract_labels(image, "O-39")
    assert labels[375, 34] == 2
    assert labels[375, 48] == 1


def test_agent_checker_rejects_intermediate_deviation_despite_correct_end():
    labels = np.zeros((1024, 1024), np.uint8)
    cv2.circle(labels, (300, 400), 18, 1, -1)
    state = {"1": {"center": [300, 400], "pixels": int((labels == 1).sum())}}
    static = np.zeros_like(labels)
    states = []
    for x in [300, 330, 300]:
        image = np.full((1024, 1024, 3), 110, np.uint8)
        cv2.circle(image, (x, 400), 18, (230, 160, 20), -1)
        # Use the ball family detector with a green circular prop.
        image[image[..., 0] == 230] = (8, 150, 15)
        states.append(measure(image, labels, state, static, "O-15"))
    assert [s["checks_passed"] for s in states] == [True, False, True]


def test_maze_checker_rejects_changed_wall_even_with_correct_route():
    labels = np.zeros((1024, 1024), np.uint8)
    static = np.zeros_like(labels)
    static[:68, :68] = 1
    image = np.full((1024, 1024, 3), (100, 80, 60), np.uint8)
    state = {"visited_cells": []}
    result = measure(image, labels, state, static, "O-39")
    assert result["wall_cell_errors"] == 1
    assert not result["checks_passed"]
    image[:68, :68] = (40, 100, 30)
    assert measure(image, labels, state, static, "O-39")["checks_passed"]


def test_missing_detection_is_never_a_pass():
    assert not frame_passes({"measurable": False}, "G-12")


def test_template_tracker_rejects_duplicates():
    from scripts.natural_omni.groundtruth_validate import template_agent

    image = np.full((200, 200, 3), (20, 110, 70), np.uint8)
    cv2.circle(image, (50, 80), 20, (12, 140, 30), -1)
    cv2.circle(image, (44, 73), 4, (190, 220, 190), -1)
    template = image[60:101, 30:71].copy()
    found = template_agent(image, template)
    assert found["measurable"]
    assert found["agent_center"] == [50, 80]
    image[130:171, 130:171] = template
    assert not template_agent(image, template)["measurable"]
