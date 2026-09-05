"""The new comparison must vary the reference while retaining the abstract video."""

import json

from PIL import Image

from scripts.natural_omni.client import sanitized_request, sha256, video_request, write_json
from scripts.natural_omni.detailed import prepare
from scripts.natural_omni.smoke import fit_box


def test_preparation_and_both_requests_retain_the_abstract_source(tmp_path):
    previous, root = tmp_path / "old", tmp_path / "new"
    directory = previous / "inputs/O-15/A"
    directory.mkdir(parents=True)
    (directory / "source.mp4").write_bytes(b"abstract original")
    (directory / "padded.mp4").write_bytes(b"abstract padded motion")
    Image.new("RGB", (1024, 1024), "white").save(directory / "first.png")
    (directory.parent / "metadata.json").write_text('{"parameters": {}}')
    (directory.parent / "original_prompt.txt").write_text("Six bounces")
    other = directory.parent / "C"
    other.mkdir()
    (other / "source.mp4").write_bytes(b"wrong natural motion source")
    write_json(
        previous / "manifest.json",
        {
            "families": [
                {
                    "family": "O-15",
                    "parameter_hash": "matched",
                    "sources": {
                        "A": {"box": fit_box(1024, 1024), "stream": {"duration": 5, "fps": 16}},
                        "C": {"original_path": str(other / "source.mp4")},
                    },
                }
            ]
        },
    )
    prepare(root, previous)
    source = root / "inputs/O-15/padded.mp4"
    assert source.read_bytes() == b"abstract padded motion"
    assert (root / "inputs/O-15/source.mp4").read_bytes() == b"abstract original"
    natural_reference = root / "natural.png"
    Image.new("RGB", (1280, 720), "green").save(natural_reference)
    requests = [
        sanitized_request(video_request(source, reference, "edit", 5))
        for reference in [root / "inputs/O-15/abstract_reference.png", natural_reference]
    ]
    assert requests[0]["input"][0]["sha256"] == requests[1]["input"][0]["sha256"] == sha256(source)
    assert requests[0]["input"][1]["sha256"] != requests[1]["input"][1]["sha256"]
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["arms"] == ["abstract_reference", "natural_reference"]
