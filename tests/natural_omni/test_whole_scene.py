"""Guard billed experiments against changed controls or unaccepted natural references."""

import json

import pytest
from PIL import Image

from scripts.natural_omni.client import sanitized_request, sha256, write_json
from scripts.natural_omni.smoke import fit_box, pad_image
from scripts.natural_omni.whole_scene import make_video_request, prepare


@pytest.fixture
def experiment(tmp_path):
    previous, root = tmp_path / "previous", tmp_path / "run"
    directory = previous / "inputs/O-15"
    directory.mkdir(parents=True)
    (directory / "source.mp4").write_bytes(b"original abstract video")
    (directory / "padded.mp4").write_bytes(b"padded full abstract video")
    (directory / "metadata.json").write_text("{}")
    (directory / "original_prompt.txt").write_text("Original task")
    Image.new("RGB", (1024, 1024), "white").save(directory / "first.png")
    pad_image(directory / "first.png", directory / "abstract_reference.png", fit_box(1024, 1024))
    item = {
        "family": "O-15",
        "source": {
            "sha256": sha256(directory / "source.mp4"),
            "box": fit_box(1024, 1024),
            "stream": {"duration": 5},
        },
    }
    write_json(previous / "manifest.json", {"families": [item]})
    prepare(root, previous)
    item = json.loads((root / "manifest.json").read_text())["families"][0]
    natural = root / "natural.png"
    Image.new("RGB", (1024, 1024), "green").save(natural)
    write_json(
        root / "reference_review.json",
        {
            "O-15": {
                "decision": "accepted_for_smoke",
                "path": "natural.png",
                "sha256": sha256(natural),
            },
        },
    )
    return root, previous, item


def test_both_arms_use_identical_full_abstract_video(experiment):
    root, _, item = experiment
    requests = [
        sanitized_request(make_video_request(root, item, arm, root / arm))
        for arm in ["abstract_reference", "natural_reference"]
    ]
    expected = sha256(root / "inputs/O-15/padded.mp4")
    assert [r["input"][0]["sha256"] for r in requests] == [expected, expected]
    assert requests[0]["input"][1]["sha256"] != requests[1]["input"][1]["sha256"]
    assert all([p["type"] for p in r["input"]] == ["video", "image", "text"] for r in requests)
    assert all(r["generation_config"]["video_config"]["task"] == "edit" for r in requests)


def test_changed_source_and_reference_are_rejected(experiment):
    root, _, item = experiment
    (root / "natural.png").write_bytes(b"unreviewed replacement")
    with pytest.raises(ValueError, match="Reviewed reference changed"):
        make_video_request(root, item, "natural_reference", root / "video")
    (root / "inputs/O-15/padded.mp4").write_bytes(b"different motion")
    with pytest.raises(ValueError, match="Abstract video changed"):
        make_video_request(root, item, "abstract_reference", root / "video")


def test_seed_variants_change_only_decoding_seed(experiment):
    root, _, item = experiment
    requests = [
        sanitized_request(
            make_video_request(root, item, "natural_reference", root / str(seed), seed=seed)
        )
        for seed in [101, 202]
    ]
    assert requests[0] != requests[1]
    assert [r["generation_config"].pop("seed") for r in requests] == [101, 202]
    assert requests[0] == requests[1]
    default = sanitized_request(
        make_video_request(root, item, "natural_reference", root / "default")
    )
    assert default == requests[0]


def test_rejected_reference_cannot_be_submitted(experiment):
    root, _, item = experiment
    write_json(root / "reference_review.json", {"O-15": {"decision": "rejected"}})
    with pytest.raises(ValueError, match="not accepted"):
        make_video_request(root, item, "natural_reference", root / "video")


def test_reprepare_cannot_overwrite_executed_prompts(experiment):
    root, previous, _ = experiment
    saved = (root / "prompts/O-15/image.txt").read_bytes()
    with pytest.raises(ValueError, match="Already prepared"):
        prepare(root, previous)
    assert (root / "prompts/O-15/image.txt").read_bytes() == saved
