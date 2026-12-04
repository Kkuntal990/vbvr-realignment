"""Release guards reject stale edits and corrupt or mismatched reference videos."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import cv2
import numpy as np
import pytest

PATH = Path(__file__).resolve().parents[1] / "scripts/blender_closure/finalize.py"
SPEC = importlib.util.spec_from_file_location("blender_closure_finalize", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def edit_fixture(tmp_path):
    p = tmp_path / "blender/Instruction_Following/O-25_test/00000/prompt.txt"
    p.parent.mkdir(parents=True)
    p.write_text("Follow the arrow.\n")
    return dict(
        domain="blender",
        family="O-25",
        sample="00000",
        before="Follow the arrow.",
        prompt="Follow the outline.",
    )


def test_edit_precondition_and_domain(tmp_path):
    edit = edit_fixture(tmp_path)
    assert len(MODULE.checked_edits(tmp_path, {"edits": [edit]})) == 1
    with pytest.raises(ValueError, match="precondition"):
        MODULE.checked_edits(tmp_path, {"edits": [{**edit, "before": "stale prompt"}]})
    with pytest.raises(ValueError, match="Invalid"):
        MODULE.checked_edits(tmp_path, {"edits": [{**edit, "domain": "abstract"}]})
    with pytest.raises(ValueError, match="duplicate"):
        MODULE.checked_edits(tmp_path, {"edits": [edit, edit]})


@pytest.fixture
def video(tmp_path):
    p = tmp_path / "video.mp4"
    writer = cv2.VideoWriter(str(p), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 64))
    assert writer.isOpened()
    for i in range(4):
        frame = np.full((64, 64, 3), 180, np.uint8)
        cv2.rectangle(frame, (i * 8, 8), (i * 8 + 10, 22), (20, 40, 220), -1)
        writer.write(frame)
    writer.release()
    meta = dict(fps=10, frames=4, height=64, width=64)
    receipt = dict(verdict="accepted", video_sha256=MODULE.sha(p))
    return p, meta, receipt


def test_decode_all_frames_and_first_frame(video):
    p, meta, receipt = video
    image = MODULE.verify_video(p, meta, receipt)
    assert image.size == (64, 64)
    cap = cv2.VideoCapture(str(p))
    ok, first = cap.read()
    cap.release()
    assert ok
    assert np.array_equal(np.asarray(image), cv2.cvtColor(first, cv2.COLOR_BGR2RGB))


@pytest.mark.parametrize("field,value", [("frames", 5), ("fps", 20), ("width", 128)])
def test_media_contract_mismatch(video, field, value):
    p, meta, receipt = video
    with pytest.raises(ValueError, match="mismatch"):
        MODULE.verify_video(p, {**meta, field: value}, receipt)


def test_changed_video_rejected_before_decode(video):
    p, meta, receipt = video
    p.write_bytes(p.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="changed video"):
        MODULE.verify_video(p, meta, receipt)


def test_unreviewed_video_rejected(video):
    p, meta, receipt = video
    with pytest.raises(ValueError, match="acceptance"):
        MODULE.verify_video(p, meta, {**receipt, "verdict": "pending"})


def test_source_archive_is_deterministic_and_content_sensitive(tmp_path):
    import os

    spec = importlib.util.spec_from_file_location("closure_prepare", PATH.with_name("prepare.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "source"
    source.mkdir()
    file = source / "scene.py"
    file.write_text("version = 1\n")
    one = module.package(source, tmp_path / "one.tar.gz")
    os.utime(file, (100, 100))
    assert module.package(source, tmp_path / "two.tar.gz") == one
    file.write_text("version = 2\n")
    assert module.package(source, tmp_path / "three.tar.gz") != one
