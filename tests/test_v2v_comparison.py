"""Contracts that prevent a full-video experiment becoming a prefix experiment."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts/natural_frontier/prepare_v2v_comparison.py"
SPEC = importlib.util.spec_from_file_location("v2v_comparison", PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.parametrize("count,fps", [(80, 16), (96, 16), (57, 16), (81, 16), (120, 24)])
def test_full_timeline_survives(count, fps):
    indices = MODULE.timeline_indices(count, fps)
    assert set(indices) == set(range(count))
    assert indices[0] == 0 and indices[-1] == count - 1
    assert 0 <= len(indices) / 24 - count / fps < 1 / 24 + 1e-8


@pytest.mark.parametrize("count,fps", [(1, 16), (0, 16), (30, 30), (80, 0)])
def test_unsupported_timeline_is_not_silently_changed(count, fps):
    with pytest.raises(ValueError):
        MODULE.timeline_indices(count, fps)


def test_cosmos_uses_full_independent_controls_and_photo():
    item = {
        "family": "O-15",
        "aspect_ratio": "1,1",
        "control_frames": 121,
        "prompt": "A green ball on a billiards table.",
    }
    spec = MODULE.cosmos_spec(item, "/outputs/test")
    assert spec["model_mode"] == "video2video"
    assert spec["num_frames"] == spec["num_video_frames_per_chunk"] == 121
    assert spec["max_frames"] == 121
    assert spec["num_first_chunk_conditional_frames"] == 1
    assert spec["vision_path"].endswith("/reference.png")
    assert spec["edge"]["control_path"].endswith("/edge.mp4")
    assert spec["blur"]["control_path"].endswith("/appearance.mp4")
    assert spec["share_vision_temporal_positions"] is True
