"""The photo timebase fix must not alter pixels or real video timing."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts/natural_frontier/run_cosmos_transfer.py"
SPEC = importlib.util.spec_from_file_location("cosmos_runner", PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.parametrize("suffix", [".png", ".jpg", ".jpeg", ".PNG"])
def test_still_anchor_uses_requested_fps(suffix: str) -> None:
    frames = object()
    wrapped = MODULE.photo_timing_reader(lambda *a, **k: (frames, 1.0, "1,1", (640, 640)))
    result = wrapped(Path("reference" + suffix), resolution="480")
    assert result[0] is frames
    assert result[2:] == ("1,1", (640, 640))
    # This is the unmodified native transfer fallback expression.
    output_fps = result[1] if result[1] > 0 else 24.0
    assert output_fps == 24.0


@pytest.mark.parametrize("fps", [1.0, 16.0, 24.0])
def test_real_video_timebase_unchanged(fps: float) -> None:
    frames = object()
    wrapped = MODULE.photo_timing_reader(lambda *a, **k: (frames, fps, "1,1", (640, 640)))
    assert wrapped(Path("control.mp4")) == (frames, fps, "1,1", (640, 640))


@pytest.mark.parametrize(
    "preferred,allowed,expected",
    [
        ([0, 1], {4, 5}, [4, 5]),
        ([0, 1, 4], {4, 5}, [4]),
        ([0, 1], {0, 1}, [0, 1]),
    ],
)
def test_affinity_never_leaves_container(preferred, allowed, expected):
    result = MODULE.allowed_cpu_affinity(preferred, allowed)
    assert result == expected
    assert set(result) <= allowed


def test_storage_wrapper_preserves_other_arguments_and_original_mapping():
    class Tensor:
        def __init__(self):
            self.canonical = object()

        def contiguous(self):
            return self.canonical

    controls = [Tensor(), Tensor()]
    target = Tensor()
    kwargs = {"control_videos": controls, "target_video": target, "fps": 24, "num_frames": 145}
    result = MODULE.contiguous_transfer_inputs(kwargs)
    assert result["control_videos"] == [tensor.canonical for tensor in controls]
    assert result["target_video"] is target.canonical
    assert result["fps"] == 24 and result["num_frames"] == 145
    assert kwargs["control_videos"] is controls and kwargs["target_video"] is target


@pytest.mark.parametrize("has_original", [False, True])
def test_progress_keeps_native_callback(has_original):
    events = []
    original = (lambda i, n: events.append(("native", i, n))) if has_original else None
    wrapped = MODULE.progress_callback(original, lambda i, n: events.append(("report", i, n)))
    wrapped(4, 50)
    assert events == ([("native", 4, 50)] if has_original else []) + [("report", 4, 50)]
