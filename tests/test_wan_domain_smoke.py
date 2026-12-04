"""Generation-boundary, timing, geometry and resume regressions for the 5B smoke."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

SCRIPTS = Path(__file__).parents[1] / "scripts/eval"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("wan_domain_smoke", SCRIPTS / "wan_domain_smoke.py")
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


def bundle(root: Path) -> dict:
    """Build a safe five-item bundle with real images and multiline prompt hashes."""
    items = []
    for domain, family, sample in smoke.SELECTION:
        key = f"{domain}/{family}/{sample}"
        revision = f"prompts-{smoke.PROFILES[domain]}"
        image = root / f"images/{key}.png"
        image.parent.mkdir(parents=True, exist_ok=True)
        size = (1280, 720) if domain == "photoreal" else (1024, 1024)
        Image.new("RGB", size, "red").save(image)
        text = "  Select the next shape.\nPreserve all other shapes.\n"
        items.append(
            {
                "key": key,
                "domain": domain,
                "record_id": f"{domain}/{revision}/In-Domain_50/{family}_task/{sample}",
                "paired_item_id": f"In-Domain_50/{family}_task/{sample}",
                "prompt_revision": revision,
                "prompt_text": text,
                "prompt_sha256": smoke.text_hash(text),
                "first_frame": {
                    "path": str(image.relative_to(root)),
                    "sha256": smoke.sha256(image),
                },
                "source_size": list(size),
                "duration_s": 2.0,
                "frames": 49,
                "content_box": smoke.content_box(size),
            }
        )
    payload = {"settings": smoke.SETTINGS, "items": items, "sources": {}}
    (root / "inputs.json").write_text(json.dumps(payload))
    return payload


@pytest.mark.parametrize("seconds,frames", [(2, 49), (5, 121), (15.2, 365), (27.25, 657)])
def test_native_duration_is_preserved(seconds, frames):
    assert smoke.frame_count(seconds) == frames
    assert 0 <= frames / 24 - seconds < 4 / 24


@pytest.mark.parametrize("seconds", [0, -1, 31, float("nan"), float("inf")])
def test_bad_or_unbounded_duration_rejected(seconds):
    with pytest.raises(ValueError):
        smoke.frame_count(seconds)


def test_letterbox_preserves_entire_widescreen_image():
    assert smoke.content_box((1280, 720)) == [0, 84, 384, 216]
    assert smoke.content_box((1024, 1024)) == [0, 0, 384, 384]


def test_exact_prompt_bytes_and_source_geometry_survive(tmp_path):
    original = bundle(tmp_path)
    checked = smoke.validate_inputs(tmp_path)
    assert checked == original
    assert checked["items"][0]["prompt_text"].startswith("  ")
    assert checked["items"][0]["prompt_text"].endswith("\n")


@pytest.mark.parametrize("mutation", ["prompt", "oracle", "path", "duplicate", "timing", "crop"])
def test_invalid_input_bundle_is_rejected(tmp_path, mutation):
    payload = bundle(tmp_path)
    item = payload["items"][0]
    if mutation == "prompt":
        item["prompt_text"] = item["prompt_text"].strip()
    elif mutation == "oracle":
        item["ground_truth"] = "answer.mp4"
    elif mutation == "path":
        item["first_frame"]["path"] = "../outside.png"
    elif mutation == "duplicate":
        payload["items"][1] = item
    elif mutation == "timing":
        item["frames"] = 60  # Reference count at 30 FPS must not become 60 at 24 FPS.
    elif mutation == "crop":
        item["content_box"] = [0, 0, 384, 216]
    (tmp_path / "inputs.json").write_text(json.dumps(payload))
    with pytest.raises(ValueError):
        smoke.validate_inputs(tmp_path)


def test_image_change_rejected(tmp_path):
    payload = bundle(tmp_path)
    Image.new("RGB", (1024, 1024), "blue").save(
        tmp_path / payload["items"][0]["first_frame"]["path"]
    )
    with pytest.raises(ValueError, match="First frame hash"):
        smoke.validate_inputs(tmp_path)


def test_failed_prediction_retains_input_identity_and_failure(tmp_path):
    item = bundle(tmp_path)["items"][0]
    receipt = {
        "status": "generation_failed",
        "error": "OOM",
        "prompt_sha256": item["prompt_sha256"],
        "first_frame_sha256": item["first_frame"]["sha256"],
    }
    row = smoke.prediction(item, receipt, tmp_path)
    assert row["status"] == "generation_failed"
    assert row["record_id"] == item["record_id"]
    assert row["first_frame_sha256"] == receipt["first_frame_sha256"]
    assert "video_path" not in row


def test_resume_does_not_trust_existing_file_or_other_recipe(tmp_path):
    item = bundle(tmp_path)["items"][0]
    with pytest.raises(ValueError, match="silently"):
        smoke.verify_resume(
            {"status": "ready", "fingerprint": "different"},
            "expected",
            tmp_path / "x.mp4",
            tmp_path / "y.mp4",
            item,
        )


def test_stream_decode_and_resume_detect_corruption(tmp_path):
    ffmpeg = pytest.importorskip("imageio_ffmpeg")
    path = tmp_path / "test.mp4"
    writer = ffmpeg.write_frames(str(path), (384, 384), fps=24, codec="libx264")
    writer.send(None)
    for _ in range(5):
        writer.send(bytes(384 * 384 * 3))
    writer.close()
    info = smoke.inspect_video(path, 5, (384, 384))
    assert info["frames"] == 5
    with pytest.raises(ValueError, match="shape/timing"):
        smoke.inspect_video(path, 9, (384, 384))
    receipt = {"status": "ready", "fingerprint": "same", "raw": info, "view": info}
    item = {"frames": 5, "content_box": [0, 0, 384, 384]}
    smoke.verify_resume(receipt, "same", path, path, item)
    receipt["raw"] = {**info, "video_sha256": "wrong"}
    with pytest.raises(ValueError, match="hash mismatch"):
        smoke.verify_resume(receipt, "same", path, path, item)
