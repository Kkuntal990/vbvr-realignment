"""Intermediate motion errors must remain visible even when the ending matches."""

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from scripts.natural_omni.spotlight_audit import audit  # noqa: E402


def test_incorrect_middle_is_detected_despite_matching_end(tmp_path):
    paths = {name: tmp_path / f"{name}.mp4" for name in ("source", "wrong")}
    for name, path in paths.items():
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 16, (1280, 720))
        assert writer.isOpened()
        try:
            for index in range(16):
                frame = np.zeros((720, 1280, 3), dtype=np.uint8)
                offset = 100 if name == "wrong" and 4 <= index <= 10 else 0
                cv2.circle(frame, (400 + 2 * index + offset, 200), 20, (161, 144, 0), -1)
                writer.write(frame)
                if name == "source" and index == 0:
                    cv2.imwrite(str(tmp_path / "reference.png"), frame)
        finally:
            writer.release()
    result = audit(paths["source"], tmp_path / "reference.png", {"wrong": paths["wrong"]})
    measured = result["videos"]["wrong"]["summary"]
    assert measured["final_center_error_px"] < 1
    assert abs(measured["final_area_ratio"] - 1) < 0.03
    assert measured["mean_foreground_iou"] < 0.7
    assert measured["min_foreground_iou"] == 0
