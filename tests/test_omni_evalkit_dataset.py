"""Manifest identity, provenance and fixed-scope score reporting regressions."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from think_gen.natural_evalkit.dataset import NaturalBench, item_key
from think_gen.natural_evalkit.runner import (
    collect_videos,
    evaluate_videos,
    prediction_manifest,
)


def write_rows(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


@pytest.fixture
def snapshot(tmp_path):
    root = tmp_path / "omni"
    root.mkdir()
    rows = []
    for family, sample, split in (
        ("G-3", "00000", "In-Domain_50"),
        ("G-3", "00001", "In-Domain_50"),
        ("O-85", "00002", "Out-of-Domain_50"),
    ):
        video = f"videos/{family}/{sample}.mp4"
        first = f"first_frames/{family}/{sample}.png"
        for filename in (video, first):
            path = root / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(filename.encode())
        rows.append(
            {
                "item_id": f"{family}/{sample}",
                "family": family,
                "sample_id": sample,
                "bench_split": split,
                "video": video,
                "video_sha256": hashlib.sha256(video.encode()).hexdigest(),
                "first_frame": first,
                "prompt": "Perform the requested operation.",
                "source_prompt": "Original operation.",
                "prompt_revision": "omni-reasoning-r1",
                "source": "single-take",
                "run": "release-run",
                "fps": 24.0,
                "frames": 120,
                "flags": [{"type": "gt_process_conflict", "detail": "Reference omits one step."}],
                "domain_edits": [{"reason": "Physical implementation."}],
                "blender_video_sha256": "a" * 64,
                "review_summary": "This must not become evaluator task input.",
            }
        )
    write_rows(root / "data.jsonl", rows)
    manifest = [
        {
            **{k: row[k] for k in ("item_id", "family", "sample_id", "bench_split", "prompt")},
            "first_frame": row["first_frame"],
            "gt_video": row["video"],
            "gt_video_sha256": row["video_sha256"],
        }
        for row in rows
    ]
    write_rows(root / "eval_items.jsonl", manifest)
    (root / "release.json").write_text(
        json.dumps({"prompt_revision": "omni-reasoning-r1", "snapshot_sha256": "b" * 64})
    )
    return root, rows, manifest


def predictions(bench):
    return [{"item_id": item.key, "video_path": item.video_path} for item in bench.items()]


def fake_evaluator(monkeypatch, outcomes):
    class Evaluator:
        def evaluate(self, info, **kwargs):
            value = outcomes.get(info["item_id"], 0.75)
            if isinstance(value, Exception):
                raise value
            return value if isinstance(value, dict) else {"score": value, "details": {}}

    monkeypatch.setattr(
        "think_gen.natural_evalkit.runner.get_evaluator", lambda family: Evaluator()
    )


def test_manifest_load_preserves_provenance_without_using_abstract_state(snapshot, tmp_path):
    root, rows, _ = snapshot
    state = tmp_path / "state" / "G-3" / "00000"
    state.mkdir(parents=True)
    (state / "input.json").write_text('{"objects": []}')
    bench = NaturalBench(root, state_root=str(tmp_path / "state"), verify_hashes=True)
    assert len(bench) == 3
    item = bench.get("G-3", "00000")
    assert item.sample == item.sample_id == "00000"
    assert item.split == "In_Domain"
    assert item.source == "single-take"
    assert item.flags == rows[0]["flags"]
    assert item.domain_edits == rows[0]["domain_edits"]
    assert item.prompt_revision == "omni-reasoning-r1"
    assert item.source_sha256 == "a" * 64
    assert item.provenance["selection_snapshot_sha256"] == "b" * 64
    assert item.state_path is None and item.is_dynamic() is None and item.camera == {}
    info = item.eval_info()
    assert info["gt_first_frame"] == str(root / rows[0]["first_frame"])
    assert info["gt_video_sha256"] == rows[0]["video_sha256"]
    assert "review_summary" not in info
    assert (
        bench.manifest_sha256
        == hashlib.sha256((root / "eval_items.jsonl").read_bytes()).hexdigest()
    )


def test_explicit_subset_manifest_does_not_expand_from_metadata(snapshot):
    root, rows, manifest = snapshot
    write_rows(root / "subset.jsonl", manifest[:1])
    bench = NaturalBench(root, manifest="subset.jsonl")
    assert [item.key for item in bench.items()] == [rows[0]["item_id"]]
    bench = NaturalBench(root, expected_ids=[rows[2]["item_id"]])
    assert [item.key for item in bench.items()] == [rows[2]["item_id"]]


def test_model_input_manifest_joins_reference_paths(snapshot):
    root, rows, manifest = snapshot
    write_rows(
        root / "model_inputs.jsonl",
        [{k: v for k, v in row.items() if not k.startswith("gt_")} for row in manifest],
    )
    bench = NaturalBench(root, manifest="model_inputs.jsonl")
    assert bench.get("G-3", "00000").video_path == str(root / rows[0]["video"])


@pytest.mark.parametrize(
    "field,value", [("prompt", "Changed instruction."), ("bench_split", "bad")]
)
def test_manifest_metadata_disagreement_rejected(snapshot, field, value):
    root, _, manifest = snapshot
    manifest[0][field] = value
    write_rows(root / "eval_items.jsonl", manifest)
    with pytest.raises(ValueError, match="mismatch"):
        NaturalBench(root)


@pytest.mark.parametrize("filename", ["eval_items.jsonl", "data.jsonl"])
def test_duplicate_dataset_id_rejected(snapshot, filename):
    root, rows, manifest = snapshot
    source = rows if filename == "data.jsonl" else manifest
    write_rows(root / filename, source + source[:1])
    with pytest.raises(ValueError, match="duplicate item_id"):
        NaturalBench(root)


def test_snapshot_hash_and_missing_media_checked(snapshot):
    root, rows, _ = snapshot
    path = root / rows[0]["video"]
    path.write_bytes(b"modified")
    with pytest.raises(ValueError, match="hash mismatch"):
        NaturalBench(root, verify_hashes=True)
    path.unlink()
    with pytest.raises(ValueError, match="missing dataset media"):
        NaturalBench(root)


def test_snapshot_paths_cannot_escape(snapshot):
    root, rows, manifest = snapshot
    rows[0]["video"] = manifest[0]["gt_video"] = "../outside.mp4"
    write_rows(root / "data.jsonl", rows)
    write_rows(root / "eval_items.jsonl", manifest)
    with pytest.raises(ValueError, match="escapes snapshot"):
        NaturalBench(root)


def test_explicit_release_prompt_revision_enforced(snapshot):
    root, rows, _ = snapshot
    rows[0]["prompt_revision"] = "unknown-revision"
    write_rows(root / "data.jsonl", rows)
    with pytest.raises(ValueError, match="revision differs"):
        NaturalBench(root)


@pytest.mark.parametrize(
    "ids,error", [([], "nonempty"), (["G-3/00000"] * 2, "unique"), (["G-3/99999"], "absent")]
)
def test_bad_dataset_scope_rejected(snapshot, ids, error):
    with pytest.raises(ValueError, match=error):
        NaturalBench(snapshot[0], expected_ids=ids)


@pytest.mark.parametrize(
    "row",
    [
        {"item_id": "G-3/00000", "family": "G-3", "sample_id": "00001"},
        {"family": "G-3", "sample": "00000", "sample_id": "00001"},
        {"family": "G-3", "sample_id": 0},
        {"item_id": "X-9/00000"},
    ],
)
def test_ambiguous_identity_rejected(row):
    with pytest.raises(ValueError):
        item_key(row)


def test_missing_predictions_keep_full_scope_denominator(snapshot, monkeypatch):
    bench = NaturalBench(snapshot[0])
    fake_evaluator(monkeypatch, {"G-3/00000": 0.9})
    result = evaluate_videos(predictions(bench)[:1], bench, progress=False)
    summary = result["summary"]["overall"]
    assert summary["valid"]
    assert summary["mean_score"] == pytest.approx(0.3)
    assert summary["family_weighted_mean_score"] == pytest.approx(0.225)
    assert summary["coverage"]["expected"] == 3
    assert summary["coverage"]["missing_predictions"] == 2
    assert summary["coverage"]["prediction_coverage"] == pytest.approx(1 / 3)
    assert result["samples"][1]["status"] == "missing_prediction"
    assert result["samples"][1]["score"] == 0.0
    assert all(sample["flags"] for sample in result["samples"])


def test_explicit_prediction_subset_and_sample_id_alias(snapshot, monkeypatch):
    bench = NaturalBench(snapshot[0])
    fake_evaluator(monkeypatch, {})
    item = bench.get("G-3", "00000")
    result = evaluate_videos(
        [{"family": item.family, "sample_id": item.sample_id, "video_path": item.video_path}],
        bench,
        expected_ids=[item.key],
        progress=False,
    )
    assert result["expected_ids"] == [item.key]
    assert result["summary"]["overall"]["mean_score"] == 0.75
    assert result["prompt_revisions"] == ["omni-reasoning-r1"]
    assert result["semantic_validation"] == "not_established"
    assert result["score_use"] == "diagnostic_only"


def test_duplicate_unexpected_and_unknown_predictions_rejected(snapshot):
    bench = NaturalBench(snapshot[0])
    rows = predictions(bench)
    with pytest.raises(ValueError, match="duplicate prediction"):
        evaluate_videos(rows + rows[:1], bench, progress=False)
    with pytest.raises(ValueError, match="unexpected predictions"):
        evaluate_videos(rows, bench, expected_ids=["G-3/00000"], progress=False)
    with pytest.raises(ValueError, match="unexpected predictions"):
        evaluate_videos([{"item_id": "G-3/99999", "video_path": "foo"}], bench, progress=False)
    with pytest.raises(ValueError, match="duplicate expected_ids"):
        evaluate_videos([], bench, expected_ids=["G-3/00000"] * 2, progress=False)


@pytest.mark.parametrize(
    "failure", [{"score": 0, "error": "decode failed"}, RuntimeError("failed")]
)
def test_evaluator_error_invalidates_official_score(snapshot, monkeypatch, failure):
    bench = NaturalBench(snapshot[0])
    fake_evaluator(monkeypatch, {"O-85/00002": failure})
    result = evaluate_videos(predictions(bench), bench, progress=False)
    summary = result["summary"]
    assert not summary["overall"]["valid"]
    assert summary["overall"]["mean_score"] is None
    assert summary["overall"]["family_weighted_mean_score"] is None
    assert summary["overall"]["clustered_bootstrap"] is None
    assert summary["overall"]["diagnostic_partial_mean_score"] == 0.75
    assert summary["overall"]["num_samples"] == 3
    assert summary["overall"]["by_task"]["O-85"] is None
    assert summary["evaluator_errors"] == ["O-85/00002"]
    assert summary["In_Domain"]["valid"]
    assert result["samples"][-1]["score"] is None


def test_unmeasurable_is_distinct_from_error_or_model_failure(snapshot, monkeypatch):
    bench = NaturalBench(snapshot[0])
    fake_evaluator(
        monkeypatch,
        {
            "O-85/00002": {
                "score": 0.5,
                "details": {
                    "task_specific_details": {"measurements": {"details": {"measurable": False}}}
                },
            }
        },
    )
    result = evaluate_videos(predictions(bench), bench, progress=False)
    summary = result["summary"]["overall"]
    assert summary["mean_score"] is None
    assert summary["coverage"]["unmeasurable"] == 1
    assert summary["coverage"]["evaluator_errors"] == 0
    assert summary["coverage"]["measurement_coverage"] == pytest.approx(2 / 3)
    assert result["samples"][-1]["diagnostic_raw_score"] == 0.5
    assert result["samples"][-1]["score"] is None


@pytest.mark.parametrize("score", [float("nan"), float("inf"), -0.1, 1.1])
def test_invalid_evaluator_scores_are_not_averaged(snapshot, monkeypatch, score):
    bench = NaturalBench(snapshot[0])
    fake_evaluator(monkeypatch, {"G-3/00000": score})
    result = evaluate_videos(predictions(bench), bench, progress=False)
    assert result["summary"]["overall"]["mean_score"] is None
    assert result["summary"]["evaluator_errors"] == ["G-3/00000"]
    json.dumps(result, allow_nan=False)


def test_manifest_prediction_paths_resolve_relative_to_manifest(snapshot, tmp_path):
    root, _, _ = snapshot
    path = tmp_path / "predictions.jsonl"
    write_rows(path, [{"item_id": "G-3/00000", "video_path": "generated.mp4"}])
    result = prediction_manifest(str(path))
    assert result[0]["video_path"] == str(tmp_path / "generated.mp4")
    report = evaluate_videos(result, NaturalBench(root), progress=False)
    assert report["samples"][0]["status"] == "missing_prediction"
    assert report["summary"]["overall"]["mean_score"] == 0


def test_all_variants_collected_so_ambiguous_predictions_are_rejected(snapshot, tmp_path):
    bench = NaturalBench(snapshot[0])
    model = tmp_path / "generated"
    for variant in ("a", "b"):
        video = model / "G-3" / "00000" / variant / "video.mp4"
        video.parent.mkdir(parents=True)
        video.write_bytes(b"prediction")
    rows = collect_videos(str(model))
    assert len(rows) == 2
    with pytest.raises(ValueError, match="duplicate prediction"):
        evaluate_videos(rows, bench, progress=False)


def test_legacy_blender_csv_and_submitted_subset_remain_compatible(tmp_path, monkeypatch):
    root = tmp_path / "blender"
    root.mkdir()
    with (root / "metadata.csv").open("w") as fh:
        writer = csv.DictWriter(fh, ["family", "sample", "video", "prompt"])
        writer.writeheader()
        for sample in ("00000", "00001"):
            (root / f"{sample}.mp4").write_bytes(b"video")
            writer.writerow(
                {"family": "G-3", "sample": sample, "video": f"{sample}.mp4", "prompt": "Sort."}
            )
    bench = NaturalBench(root)
    fake_evaluator(monkeypatch, {})
    result = evaluate_videos(predictions(bench)[:1], bench, progress=False)
    assert "semantic_validation" not in result and "score_use" not in result
    assert result["summary"]["overall"]["num_samples"] == 1
    assert result["summary"]["overall"]["mean_score"] == 0.75
    strict = evaluate_videos(
        predictions(bench)[:1],
        bench,
        expected_ids=[item.key for item in bench.items()],
        progress=False,
    )
    assert strict["summary"]["overall"]["mean_score"] == 0.375


@pytest.mark.skipif(
    not Path("outputs/omni-reasoning-20261007/repo/eval_items.jsonl").exists(),
    reason="Omni snapshot unavailable",
)
def test_real_frozen_omni_membership_and_split():
    bench = NaturalBench("outputs/omni-reasoning-20261007/repo")
    assert len(bench) == 409 and len(bench.families()) == 97
    assert sum(item.split == "In_Domain" for item in bench.items()) == 208
    assert sum(item.split == "Out_of_Domain" for item in bench.items()) == 201
    assert {item.prompt_revision for item in bench.items()} == {"omni-reasoning-r1"}


def test_hub_cache_blob_symlink_is_a_valid_snapshot_media_path(snapshot, tmp_path):
    root, rows, _ = snapshot
    video = root / rows[0]["video"]
    blob = tmp_path / "cache-blob"
    blob.write_bytes(video.read_bytes())
    video.unlink()
    video.symlink_to(blob)
    assert NaturalBench(root, verify_hashes=True).get("G-3", "00000").video_path == str(video)


def test_empty_prediction_manifest_reports_every_generation_missing(snapshot, tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_text("")
    predictions = prediction_manifest(str(path))
    result = evaluate_videos(predictions, NaturalBench(snapshot[0]), progress=False)
    assert result["summary"]["overall"]["coverage"]["missing_predictions"] == 3
    assert result["summary"]["overall"]["mean_score"] == 0
