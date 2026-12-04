"""Campaign boundaries, shard accounting, adapter coverage and media checks."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

SCRIPTS = Path(__file__).parents[1] / "scripts/eval"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location(
    "campaign", SCRIPTS / "natural_checkpoint_campaign.py"
)
campaign = importlib.util.module_from_spec(spec)
spec.loader.exec_module(campaign)


@pytest.fixture
def inputs(tmp_path):
    import hashlib

    manifests = []
    for domain in ["blender", "photoreal"]:
        records = []
        for family in ["G-131", "O-15"]:
            for n in range(5):
                image = tmp_path / f"{domain}-{family}-{n}.png"
                Image.new(
                    "RGB", (1280, 720) if domain == "photoreal" else (1024, 1024), "blue"
                ).save(image)
                text = "  Exact prompt\nwith two lines.  "
                revision = "blender-closure-r2" if domain == "blender" else "prompts-r15"
                paired = f"In-Domain_50/{family}_task/{n:05}"
                records.append(
                    {
                        "domain": domain,
                        "family": family,
                        "sample": f"{n:05}",
                        "record_id": f"{domain}/{revision}/{paired}",
                        "paired_item_id": paired,
                        "prompt_revision": revision,
                        "prompt_text": text,
                        "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(),
                        "first_frame": {"path": image.name, "sha256": campaign.sha256(image)},
                        "media": {"duration_seconds": 5.0},
                        "answer": "must_not_be_exported",
                        "video": {"path": "do-not-open-reference.mp4"},
                    }
                )
        records += [{"family": "unselected"} for _ in range(490)]
        path = tmp_path / f"{domain}.json"
        path.write_text(json.dumps({"records": records, "source": {"root": str(tmp_path)}}))
        manifests.append(path)
    out = tmp_path / "inputs"
    campaign.prepare(
        manifests,
        Path(__file__).parents[1] / "configs/natural_evalkit/checkpoint-campaign-20261023.json",
        out,
    )
    return out


def test_safe_generation_fields_exact_text_and_updated_release(inputs):
    data = campaign.validate_inputs(inputs)
    assert len(data["configurations"]) * len(data["items"]) == 280
    assert len(data["pending_configurations"]) == 2
    for item in data["items"]:
        assert "answer" not in item and "video" not in item
        assert item["prompt_text"] == "  Exact prompt\nwith two lines.  "
        if item["domain"] == "blender":
            assert item["prompt_revision"] == "blender-closure-r2"
        else:
            assert item["content_box"] == [0, 84, 384, 216]


@pytest.mark.parametrize("mutation", ["oracle", "prompt", "frames", "duplicate", "expert"])
def test_invalid_campaign_inputs_fail_before_gpu_use(inputs, mutation):
    path = inputs / "inputs.json"
    data = json.loads(path.read_text())
    if mutation == "oracle":
        data["items"][0]["expected_target"] = 0
    elif mutation == "prompt":
        data["items"][0]["prompt_text"] = "changed"
    elif mutation == "frames":
        data["items"][0]["frames"] = 49
    elif mutation == "duplicate":
        data["items"][1] = data["items"][0]
    else:
        data["configurations"][0]["artifacts"][1] = data["configurations"][0]["artifacts"][0]
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        campaign.validate_inputs(inputs)


def test_shards_are_disjoint_and_cover_every_condition(inputs):
    data = campaign.validate_inputs(inputs)
    for count in [1, 2, 4]:
        shards = [campaign.selected_items(data, n, count) for n in range(count)]
        ids = [i["record_id"] for shard in shards for i in shard]
        assert len(ids) == len(set(ids)) == 20
    assert {i["domain"] for i in campaign.selected_items(data, 0, 1, smoke=True)} == {
        "blender",
        "photoreal",
    }
    assert {i["key"].split("/")[1] for i in campaign.selected_items(data, 0, 1, smoke=True)} == {
        "G-131",
        "O-15",
    }


@pytest.mark.parametrize("duration", [2, 5, 6, 8.01, 15.2, 27.25])
def test_temporal_policy_preserves_duration_for_both_models(duration):
    count = campaign.frames_for(duration)
    assert count % 8 == 1 and count % 4 == 1
    assert 0 <= count / 24 - duration < 8 / 24


def test_lora_audit_rejects_silent_key_omission_and_shape_mismatch():
    tensors = {
        "audio_attn.lora_A.weight": SimpleNamespace(shape=(32, 64)),
        "audio_attn.lora_B.weight": SimpleNamespace(shape=(128, 32)),
    }
    modules = {"audio_attn": SimpleNamespace(in_features=64, out_features=128)}
    assert campaign.validate_lora_mapping(tensors, modules, 1) == {"audio_attn"}
    with pytest.raises(ValueError, match="absent"):
        campaign.validate_lora_mapping(tensors, {}, 1)
    with pytest.raises(ValueError, match="inventory"):
        campaign.validate_lora_mapping(tensors, modules, 2)
    modules["audio_attn"].out_features = 64
    with pytest.raises(ValueError, match="shape"):
        campaign.validate_lora_mapping(tensors, modules, 1)


def test_video_inspection_rejects_short_output(tmp_path):
    import imageio_ffmpeg

    path = tmp_path / "test.mp4"
    writer = imageio_ffmpeg.write_frames(str(path), (32, 32), fps=24)
    writer.send(None)
    for _ in range(9):
        writer.send(bytes([120]) * 32 * 32 * 3)
    writer.close()
    assert campaign.inspect_video(path, 9, (32, 32))["frames"] == 9
    with pytest.raises(ValueError, match="verification"):
        campaign.inspect_video(path, 17, (32, 32))


def test_parallel_prefetch_checks_complete_bytes_in_order(tmp_path):
    import hashlib

    path = tmp_path / "weight.bin"
    # Cross a chunk boundary with non-identical blocks and a short final block.
    data = bytes(range(256)) * (16 * 1024**2 // 256) + b"short-last-block"
    path.write_bytes(data)
    expected = hashlib.sha256(data).hexdigest()
    assert campaign.prefetch_verified_file(path, expected)["bytes"] == len(data)
    with pytest.raises(ValueError, match="CPU verification"):
        campaign.prefetch_verified_file(path, "0" * 64)
