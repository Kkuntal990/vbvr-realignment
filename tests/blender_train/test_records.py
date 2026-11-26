"""Host-side tests: task records, the O-53 adapter and gate G1's own controls."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o53
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render
from think_gen.blender_train.record import TaskRecord, rgb


def o53_clip(hours: int = 7, h: int = 10, m: int = 0) -> SourceClip:
    """A synthetic O-53 clip with the generator's parameter layout."""
    return SourceClip(
        family="O-53",
        clip_id="00000001",
        video="O-53_clock_data-generator/clock_task/clock_00000001/ground_truth.mp4",
        prompt=f"The clock shows {h}:{m:02d}. Show what the clock will look like after "
        f"{hours} hours.",
        parameters={
            "initial_hour": h,
            "initial_minute": m,
            "final_hour": (h + hours) % 12,
            "final_minute": m,
            "hours_to_add": hours,
            "objects": [
                {
                    "symbol": "clock_face",
                    "center": [512, 512],
                    "radius": 409,
                    "background_color": "#FFFACD",
                    "border_color": "black",
                    "number_style": "roman",
                },
                {"symbol": "hour_hand", "color": "#8B0000", "length": 204.5},
                {"symbol": "minute_hand", "color": "#4169E1", "length": 286.3},
                {"symbol": "center", "position": [512, 512]},
            ],
        },
    )


def test_rgb_parsing() -> None:
    assert rgb("#FF8000") == (255, 128, 0)
    assert rgb("gray") == (128, 128, 128)
    assert rgb([1, 2, 3, 4]) == (1, 2, 3)
    with pytest.raises(ValueError):
        rgb("not-a-colour")


def test_record_round_trip() -> None:
    rec = adapters.build(o53_clip())
    again = TaskRecord.from_dict(rec.to_dict())
    assert again.to_dict() == rec.to_dict()
    again.validate()


def test_o53_timing_and_answer() -> None:
    rec = adapters.build(o53_clip(hours=7, h=10, m=0))
    hand = rec.entity("hour_hand")
    assert rec.frames == 120 and len(hand.track) == 120
    # 10:00 -> hour hand at 90 - 300 = -210 deg; holds until the move starts.
    assert hand.state(0)["angle"] == pytest.approx(-210.0)
    assert hand.state(o53.MOVE_START)["angle"] == pytest.approx(-210.0)
    # 7 hours later = 5:00 -> -210 - 210 = -420 deg, held to the end.
    assert hand.state(o53.MOVE_END)["angle"] == pytest.approx(-420.0)
    assert hand.state(119)["angle"] == pytest.approx(-420.0)
    assert rec.answer["final_hour_angle"] == pytest.approx(300.0)
    assert "final_time_disagrees_with_parameters" not in rec.flags


def test_o53_twelve_oclock_is_not_flagged() -> None:
    rec = adapters.build(o53_clip(hours=4, h=8, m=43))
    assert "final_time_disagrees_with_parameters" not in rec.flags


def test_o53_answer_blind_first_frame() -> None:
    """The first frame must not depend on the answer (plan, defect class 7)."""
    a = adapters.build(o53_clip(hours=3))
    b = adapters.build(o53_clip(hours=17))
    assert [e.state(0) for e in a.entities] == [e.state(0) for e in b.entities]


def _write_video(rec: TaskRecord, path: Path) -> None:
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), rec.fps, (1024, 1024))
    for f in range(rec.frames):
        w.write(cv2.cvtColor(np.asarray(render(rec, f)), cv2.COLOR_RGB2BGR))
    w.release()


@pytest.fixture(scope="module")
def self_video(tmp_path_factory: pytest.TempPathFactory) -> tuple[TaskRecord, Path]:
    rec = adapters.build(o53_clip(hours=5, h=2, m=30))
    path = tmp_path_factory.mktemp("g1") / "self.mp4"
    _write_video(rec, path)
    return rec, path


def test_g1_accepts_its_own_raster(self_video: tuple[TaskRecord, Path]) -> None:
    rec, path = self_video
    res = check_clip(rec, path)
    assert res.passed, res.reasons


@pytest.mark.parametrize("kind", ["drop", "shift", "late", "recolor"])
def test_g1_rejects_broken_records(self_video: tuple[TaskRecord, Path], kind: str) -> None:
    rec, path = self_video
    assert not check_clip(perturb(rec, kind), path).passed
