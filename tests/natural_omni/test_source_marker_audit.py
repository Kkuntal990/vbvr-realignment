"""Offline evidence must reject motion, disappearance and non-growing rings."""

import copy

import cv2
import numpy as np
import pytest

from scripts.natural_omni import source_marker_audit as audit
from scripts.natural_omni import source_plan_revision as revision
from scripts.natural_omni.client import sha256, write_json


def ring_frames(radii=(None, None, 12, 16, 20, 24, 28, 28, 28)):
    first = np.full((160, 160, 3), 255, np.uint8)
    cv2.circle(first, (80, 80), 6, (200, 100, 20), -1)
    cv2.rectangle(first, (12, 12), (24, 24), (40, 180, 50), -1)
    frames = []
    for radius in radii:
        frame = first.copy()
        if radius is not None:
            cv2.circle(frame, (80, 80), radius, (0, 0, 230), 2)
        frames.append(frame)
    return frames


def stub_source(tmp_path, monkeypatch, frames):
    source = tmp_path / "ground_truth.mp4"
    source.write_bytes(b"synthetic pinned source; decoder stub supplies native frames")
    monkeypatch.setattr(audit, "frame_iterator", lambda _: iter(enumerate(frames)))
    item = {
        "family": "G-test",
        "sample": "00000",
        "source_sha256": sha256(source),
        "stream": {"fps": 10, "frames": len(frames), "duration": len(frames) / 10},
    }
    return source, item


def test_expansion_measures_native_clock_and_full_duration(tmp_path, monkeypatch):
    source, item = stub_source(tmp_path, monkeypatch, ring_frames())
    result = audit.measure(source, item)
    assert result["status"] == "measured"
    assert result["first_visible_frame"] == 2
    assert result["first_visible_s"] == 0.2
    assert result["last_growth_frame"] == 6
    assert result["last_growth_s"] == 0.6
    assert result["full_duration_s"] == 0.9
    assert result["actual_last_timestamp_s"] == 0.8
    assert result["object_count_inferred"] is False
    assert result["source_sha256"] == item["source_sha256"]


@pytest.mark.parametrize(
    "fault", ["transient_motion", "filled_growth", "disappearance", "fixed_ring"]
)
def test_scope_rejects_nonstatic_or_nongradual_changes(tmp_path, monkeypatch, fault):
    frames = ring_frames()
    if fault == "transient_motion":
        # Endpoints still look valid; only an intermediate frame exposes the motion.
        cv2.rectangle(frames[4], (12, 12), (24, 24), (255, 255, 255), -1)
        cv2.rectangle(frames[4], (30, 12), (42, 24), (40, 180, 50), -1)
    elif fault == "filled_growth":
        for i in range(2, len(frames)):
            cv2.circle(frames[i], (80, 80), min(28, 4 * i + 4), (0, 0, 230), -1)
    elif fault == "disappearance":
        frames[5] = frames[0].copy()
    else:
        frames = ring_frames((None, None, 28, 28, 28, 28))
    source, item = stub_source(tmp_path, monkeypatch, frames)
    assert audit.measure(source, item)["status"] == "abstained"


def test_gradual_border_onset_precedes_strong_black_threshold(tmp_path, monkeypatch):
    first = np.full((160, 160, 3), 255, np.uint8)
    cv2.circle(first, (80, 80), 25, (180, 200, 210), -1)
    mask = np.zeros((160, 160), np.uint8)
    cv2.circle(mask, (80, 80), 25, 1, 2)
    frames = []
    for darkening in (0, 0, 8, 40, 80, 140, 170):
        frame = first.copy()
        frame[mask.astype(bool)] = np.clip(
            frame[mask.astype(bool)].astype(np.int16) - darkening, 0, 255
        ).astype(np.uint8)
        frames.append(frame)
    source, item = stub_source(tmp_path, monkeypatch, frames)
    result = audit.measure(source, item)
    assert result["status"] == "measured"
    assert result["kind"] == "gradually_darkening_answer_border"
    assert result["first_visible_frame"] == 2
    assert result["last_growth_frame"] == 6
    assert result["frames"][2]["mean_channel_darkening"] == 8


def test_hash_or_incomplete_decode_cannot_produce_measurement(tmp_path, monkeypatch):
    source, item = stub_source(tmp_path, monkeypatch, ring_frames())
    bad = copy.deepcopy(item)
    bad["source_sha256"] = "incorrect"
    with pytest.raises(ValueError, match="SHA mismatch"):
        audit.measure(source, bad)
    item["stream"]["frames"] += 1
    assert audit.measure(source, item)["status"] == "abstained"


def test_stricter_abstention_retires_previous_active_measurement(tmp_path, monkeypatch):
    source, item = stub_source(tmp_path, monkeypatch, ring_frames())
    item["source_prefix"] = "test-source"
    target_source = tmp_path / "source/test-source/ground_truth.mp4"
    target_source.parent.mkdir(parents=True)
    target_source.write_bytes(source.read_bytes())
    write_json(tmp_path / "manifest.json", {"samples": [item]})
    target = tmp_path / "inputs/G-test/00000/recovered-geometry.json"
    write_json(
        target,
        {
            "source_sha256": item["source_sha256"],
            "other_evidence": "keep",
            "static_annotation_measurement": {"version": "old"},
            "measurement_sha256": "old-sha",
            "measurement_artifact": "old-path",
        },
    )
    monkeypatch.setattr(
        audit,
        "measure",
        lambda *args: {
            "version": audit.VERSION,
            "source_sha256": item["source_sha256"],
            "status": "abstained",
            "reason": "synthetic stricter check",
        },
    )
    audit.run(tmp_path, None)
    assert audit.read(target) == {"source_sha256": item["source_sha256"], "other_evidence": "keep"}
    history = (
        tmp_path
        / "preflight/source-marker-measurement-history/old/G-test"
        / "00000-recovered-geometry.json"
    )
    assert audit.read(history)["static_annotation_measurement"]["version"] == "old"


def test_plan_revision_changes_only_temporal_fields(tmp_path, monkeypatch):
    source, item = stub_source(tmp_path, monkeypatch, ring_frames())
    measurement = audit.measure(source, item)
    plan = {
        "scene": "Natural kitchen",
        "object_mapping": "Shapes are fondants",
        "opening": "Seven shapes",
        "final_state": "Bottom-right target selected",
        "camera": "Fixed overhead",
        "uncertainties": "Unknown material roughness",
        "image_instruction": "Preserve exactly this image prompt.\nIncluding newlines.",
        "events": "Wrong onset 0.55 seconds",
        "video_instruction": "Wrong abrupt ring",
    }
    original = copy.deepcopy(plan)
    result = revision.revise(plan, measurement)
    assert plan == original
    assert {k for k in result if result[k] != plan[k]} == {"events", "video_instruction"}
    assert "0.200000s" in result["events"]
    assert "continuously" in result["events"]
    assert plan["final_state"] in result["video_instruction"]
    assert result["image_instruction"] == original["image_instruction"]
    measurement["kind"] = "unknown_ring_behavior"
    with pytest.raises(ValueError, match="vetted applicable"):
        revision.revise(plan, measurement)


def test_plan_revision_refuses_frozen_remote_source(tmp_path, monkeypatch):
    source, item = stub_source(tmp_path, monkeypatch, ring_frames())
    raw = tmp_path / "preflight/source-plan-audit-assets/plans/G-test/00000/attempt-01/raw.txt"
    write_json(raw, {"image_instruction": "Never modify frozen source"})
    write_json(
        raw.with_name("response.json"),
        {
            "status": "completed",
            "output_sha256": sha256(raw),
        },
    )
    write_json(tmp_path / "manifest.json", {"samples": [item]})

    class Frozen:
        status_code = 200

    monkeypatch.setattr(revision.requests, "get", lambda *a, **k: Frozen())
    rows = revision.run(tmp_path, "http://unused.invalid", set())
    assert rows[0]["status"] == "skipped"
    assert "frozen" in rows[0]["reason"]
    assert not list(tmp_path.glob("plans/**/reviewed-plan.json"))
