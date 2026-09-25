"""Coverage, media pairing and resumability contracts for the 200-example run."""

import base64
import json
import random
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

from scripts.natural_omni import benchmark_pipeline as pipeline
from scripts.natural_omni.benchmark_batch import SPLITS, select
from scripts.natural_omni.benchmark_segments import intervals
from scripts.natural_omni.client import sha256, write_json


def bench_files():
    return [
        f"{split}/G-{offset + family}_task/{sample:05d}/ground_truth.mp4"
        for offset, split in zip((0, 50), SPLITS, strict=True)
        for family in range(50)
        for sample in range(5)
    ]


def test_selection_exact_coverage_distinct_sources_and_order_independence():
    files = bench_files()
    expected = select(files)
    random.Random(9).shuffle(files)
    assert select(files) == expected
    assert len(expected) == 200
    assert set(Counter(s["family"] for s in expected).values()) == {2}
    assert Counter(s["split"] for s in expected) == {split: 100 for split in SPLITS}
    assert {s["sample"] for s in expected} == {"00000", "00001"}


def test_reorganized_superset_or_missing_family_is_rejected():
    with pytest.raises(ValueError, match="50 families"):
        select(bench_files() + [f"{SPLITS[0]}/G-900_extra/00000/ground_truth.mp4"])
    with pytest.raises(ValueError, match="five distinct"):
        select(bench_files()[1:])


def test_duplicate_source_content_uses_next_distinct_id():
    files = bench_files()
    duplicate = {files[0]: "same-video", files[1]: "same-video"}
    selection = select(files, duplicate)
    pair = [s for s in selection if s["family"] == "G-0"]
    assert [s["sample"] for s in pair] == ["00000", "00002"]


def completed(directory: Path, kind: str, data: bytes):
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / {"image": "raw.jpg", "video": "raw.mp4", "text": "raw.txt"}[kind]
    output.write_bytes(data)
    write_json(
        directory / "response.json",
        {
            "status": "completed",
            "kind": kind,
            "output_sha256": sha256(output),
        },
    )


def test_image_selection_ignores_failed_review_validation(tmp_path):
    from scripts.natural_omni.benchmark_run import image_selection

    base = tmp_path / "image-reviews/G-21/00000"
    completed(base / "attempt-01", "text", b"{}")
    write_json(base / "attempt-01/validation-error.json", {"error": "Missing score"})
    assert image_selection(tmp_path, "G-21", "00000") is None


def test_native_frame_measurements_are_pinned_and_reject_other_sources(tmp_path):
    item = {
        "family": "G-131", "sample": "00001",
        "source_sha256": "native", "padded_sha256": "padded",
    }
    path = tmp_path / "inputs/G-131/00001/recovered-geometry.json"
    assert pipeline.source_measurements(tmp_path, item) == []
    write_json(path, {"source_sha256": "native", "onset_frame": 22, "fps": 30})
    evidence = pipeline.source_measurements(tmp_path, item)
    assert evidence[0]["data"]["onset_frame"] == 22
    assert evidence[0]["sha256"] == sha256(path)
    write_json(path, {"source_sha256": "another-source", "onset_frame": 22})
    with pytest.raises(ValueError, match="pinned source"):
        pipeline.source_measurements(tmp_path, item)


@pytest.fixture
def run_root(tmp_path):
    samples = []
    for number, color in (("00000", "red"), ("00001", "blue")):
        inputs = tmp_path / "inputs/G-21" / number
        inputs.mkdir(parents=True)
        (inputs / "padded.mp4").write_bytes(number.encode())
        Image.new("RGB", (32, 32), color).save(inputs / "first.png")
        Image.new("RGB", (1280, 720), color).save(inputs / "first-padded.png")
        item = {
            "family": "G-21",
            "sample": number,
            "source_prompt": "source task",
            "stream": {"width": 32, "height": 32, "duration": 0.833333},
            "box": {
                "x": 280,
                "y": 0,
                "width": 720,
                "height": 720,
                "source_width": 32,
                "source_height": 32,
            },
            "padded_sha256": sha256(inputs / "padded.mp4"),
            "first_sha256": sha256(inputs / "first-padded.png"),
            "native_first_sha256": sha256(inputs / "first.png"),
            "video_edit_eligible": True,
        }
        samples.append(item)
        plan = {key: key + " " + number for key in pipeline.PLAN_FIELDS}
        completed(
            tmp_path / "plans/G-21" / number / "attempt-01", "text", json.dumps(plan).encode()
        )
        image_dir = tmp_path / "images/G-21" / number / "attempt-01"
        completed(image_dir, "image", b"fake original image")
        Image.new("RGB", (1280, 720), color).save(image_dir / "reference.png")
        write_json(
            tmp_path / "selections/G-21" / f"{number}.json",
            {
                "image_attempt": str(image_dir.relative_to(tmp_path)),
                "reference_sha256": sha256(image_dir / "reference.png"),
            },
        )
    write_json(
        tmp_path / "manifest.json",
        {
            "samples": samples,
            "image_model": "gemini-3.1-flash-image",
            "video_model": "gemini-omni-1.1-flash",
            "analysis_model": "analysis",
            "seed": 202,
            "reservation_ceiling_usd": 900,
        },
    )
    return tmp_path


def test_each_video_gets_its_own_complete_source_and_selected_reference(run_root, monkeypatch):
    requests = []

    def generate(request, directory, kind, ledger, budget):
        requests.append(request)
        completed(directory, kind, b"generated full video")

    monkeypatch.setattr(pipeline, "generate", generate)
    monkeypatch.setattr(pipeline, "snapshot", lambda *args: {})
    for number in ("00000", "00001"):
        pipeline.worker(run_root, "videos", "G-21", number, 1)
    for number, request in zip(("00000", "00001"), requests, strict=True):
        content = request["input"][0]["content"]
        assert base64.b64decode(content[0]["data"]) == number.encode()
        reference = run_root / "images/G-21" / number / "attempt-01/reference.png"
        assert base64.b64decode(content[1]["data"]) == reference.read_bytes()
        assert "<VIDEO_0>" in content[2]["text"] and "<IMAGE_REF_0>" in content[2]["text"]
        assert number in content[2]["text"]
        assert request["generation_config"] == {"video_config": {"task": "edit"}, "seed": 202}
        assert request["model"] == "gemini-omni-1.1-flash"


def test_long_source_refused_before_any_api_request(run_root, monkeypatch):
    manifest = pipeline.read(run_root / "manifest.json")
    manifest["samples"][0]["video_edit_eligible"] = False
    manifest["samples"][0]["stream"]["duration"] = 14
    write_json(run_root / "manifest.json", manifest)
    monkeypatch.setattr(pipeline, "generate", lambda *a: pytest.fail("Unexpected API call"))
    with pytest.raises(ValueError, match="no trimming"):
        pipeline.worker(run_root, "videos", "G-21", "00000", 1)


def test_five_seeds_share_source_reference_and_prompt_in_separate_attempts(run_root, monkeypatch):
    manifest = pipeline.read(run_root / "manifest.json")
    manifest["seeds"] = [101, 202, 303, 404, 505]
    write_json(run_root / "manifest.json", manifest)
    requests = []

    def generate(request, directory, kind, ledger, budget):
        requests.append((directory, request))
        completed(directory, kind, b"generated video")

    monkeypatch.setattr(pipeline, "generate", generate)
    monkeypatch.setattr(pipeline, "snapshot", lambda *args: {})
    for seed in manifest["seeds"]:
        pipeline.worker(run_root, "videos", "G-21", "00000", 1, seed)
    assert len({str(directory) for directory, _ in requests}) == 5
    assert {r["generation_config"]["seed"] for _, r in requests} == set(manifest["seeds"])
    assert all(r["input"] == requests[0][1]["input"] for _, r in requests)
    assert all(
        f"seed-{r['generation_config']['seed']}" in str(directory) for directory, r in requests
    )


def test_completed_run_resumes_without_post_and_detects_tampering(run_root, monkeypatch):
    directory = run_root / "videos/G-21/00000/attempt-01"
    completed(directory, "video", b"original output")
    monkeypatch.setattr(pipeline, "bounded_run", lambda *a: pytest.fail("Unexpected worker"))
    pipeline.run_stage(run_root, "videos", ["G-21"], ["00000"], 1, 1)
    assert (
        pipeline.read(run_root / "videos-attempt-01-batch.json")[0]["status"] == "already_completed"
    )
    (directory / "raw.mp4").write_bytes(b"changed output")
    with pytest.raises(ValueError, match="Changed completed artifact"):
        pipeline.latest(run_root, "videos", "G-21", "00000")


def test_source_tampering_refused_before_post(run_root, monkeypatch):
    (run_root / "inputs/G-21/00000/padded.mp4").write_bytes(b"different source")
    monkeypatch.setattr(pipeline, "generate", lambda *a: pytest.fail("Unexpected API call"))
    with pytest.raises(ValueError, match="Pinned input"):
        pipeline.worker(run_root, "videos", "G-21", "00000", 1)


def test_review_for_an_older_video_is_not_attached_to_a_replacement(run_root):
    old = run_root / "videos/G-21/00000/attempt-01"
    new = run_root / "videos/G-21/00000/attempt-02"
    review = run_root / "video-reviews/G-21/00000/attempt-01"
    completed(old, "video", b"old output")
    completed(new, "video", b"new output")
    completed(review, "text", b"review for old output")
    write_json(review / "evidence.json", {"video_sha256": sha256(old / "raw.mp4")})
    assert pipeline.latest(run_root, "video-reviews", "G-21", "00000") is None
    matching = review.with_name("attempt-02")
    completed(matching, "text", b"review for new output")
    write_json(matching / "evidence.json", {"video_sha256": sha256(new / "raw.mp4")})
    assert pipeline.latest(run_root, "video-reviews", "G-21", "00000") == matching


def test_image_review_retry_matches_evidence_and_does_not_retry_unknown_post(run_root):
    from scripts.natural_omni.benchmark_run import next_job

    (run_root / "selections/G-21/00000.json").unlink()
    item = pipeline.read(run_root / "manifest.json")["samples"][0]
    image = run_root / "images/G-21/00000/attempt-01"
    failed = run_root / "image-reviews/G-21/00000/attempt-01"
    evidence = {
        "image_attempt": str(image.relative_to(run_root)),
        "reference_sha256": sha256(image / "reference.png"),
    }
    write_json(failed / "evidence.json", evidence)
    write_json(failed / "response.json", {"status": "request_failed_or_unknown"})
    assert next_job(run_root, item) == ("image-reviews", 1)
    retry = failed.with_name("attempt-02")
    completed(retry, "text", json.dumps({"usable": False, "correction": "Fix layout"}).encode())
    write_json(retry / "evidence.json", evidence)
    assert next_job(run_root, item) == ("images", 2)
    replacement = image.with_name("attempt-02")
    completed(replacement, "image", b"second image")
    Image.new("RGB", (1280, 720), "green").save(replacement / "reference.png")
    assert next_job(run_root, item) == ("image-reviews", 3)


@pytest.mark.parametrize("frames,fps", [(136, 10), (28, 2), (195, 15), (228, 15), (599, 29.97)])
def test_segments_cover_full_native_clock_once_without_exceeding_limit(frames, fps):
    chunks = intervals(frames, fps)
    assert chunks[0][0] == 0 and chunks[-1][1] == frames
    assert [i for a, b in chunks for i in range(a, b)] == list(range(frames))
    assert all((b - a) / fps <= 10 for a, b in chunks)
