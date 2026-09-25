"""Input revisions preserve immutable API evidence and recover cleanly on local failures."""

import fcntl
import json
from pathlib import Path

import pytest

from scripts.natural_omni import campaign_revision as revision

SEEDS = [101, 202, 303, 404, 505]


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(revision.encoded(value))


def fixture(tmp_path):
    root = tmp_path / "run"
    family, number = "G-131", "00003"
    put(root / "manifest.json", {"samples": [{"family": family, "sample": number}], "seeds": SEEDS})
    image = "images/G-131/00003/attempt-01/reference.png"
    plan = "plans/G-131/00003/attempt-01/reviewed-plan.json"
    (root / image).parent.mkdir(parents=True)
    (root / image).write_bytes(b"old reference bytes")
    put(root / plan, {"events": "old motion description"})
    put(root / "plans/G-131/00003/attempt-01/raw.txt", {"provider": "original raw plan"})
    selection = {
        "image_attempt": str(Path(image).parent),
        "reference_sha256": revision.sha(root / image),
    }
    put(root / "selections/G-131/00003.json", selection)
    spec = {
        "family": family,
        "sample": number,
        "seeds": SEEDS,
        "plan": plan,
        "plan_sha256": revision.sha(root / plan),
        "reference": image,
        "reference_sha256": revision.sha(root / image),
        "same_reference_and_prompt_across_seeds": True,
    }
    put(root / "generation-specs/G-131/00003.json", spec)
    put(root / "best-of-five/G-131/00003.json", {"best_available": {"seed": 202}})
    candidates = []
    for seed in SEEDS:
        directory = root / f"videos/{family}/{number}/seed-{seed}/attempt-01"
        put(directory / "request.json", {"model": "google", "seed": seed})
        (directory / "prompt.txt").write_text("actual submitted old prompt")
        if seed == 202:
            (directory / "raw.mp4").write_bytes(b"retained old video")
            response = {"status": "completed", "output_sha256": revision.sha(directory / "raw.mp4")}
        elif seed == 101:
            response = {
                "status": "request_failed_or_unknown",
                "error": "no response before deadline",
            }
        else:
            response = {"status": "request_failed_or_unknown", "error": "Google HTTP 500: error"}
        put(directory / "response.json", response)
        candidates.append(
            {
                "seed": seed,
                "video": str((directory / "raw.mp4").relative_to(root)) if seed == 202 else None,
                "review": "old-review.json" if seed == 202 else None,
                "inventory": "old-inventory.json" if seed == 202 else None,
            }
        )
    put(
        root / "campaign-state.json",
        {
            "updated_unix": 42,
            "active_jobs": 0,
            "counts": {
                "references": 7,
                "videos": 1,
                "candidate_reviews": 1,
                "candidate_inventories": 1,
                "selections": 1,
                "plans": 10,
            },
            "samples": [
                {
                    "family": family,
                    "sample": number,
                    "reference": image,
                    "selection": "best-of-five/G-131/00003.json",
                    "candidates": candidates,
                },
                {
                    "family": "G-18",
                    "sample": "00000",
                    "reference": "another-image",
                    "selection": None,
                    "candidates": [],
                },
            ],
        },
    )
    evidence = root / "preflight/geometry-audit.json"
    put(evidence, {"center_shift_px": 184, "source_motion_timing": "measured"})
    kwargs = dict(
        revision=1,
        reason="Reference center shifts 184 pixels and the event clock is wrong.",
        input_change="Use a measured geometry gate and source frame timestamps in the new plan.",
        evidence=evidence,
    )
    return root, kwargs


def run(root, kwargs):
    return revision.supersede(root, "G-131", "00003", **kwargs)


def snapshot(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and p.name != "controller.lock"
    }


def test_archives_exact_inputs_marks_outcomes_and_clears_only_source(tmp_path):
    root, kwargs = fixture(tmp_path)
    before = snapshot(root)
    result = run(root, kwargs)
    assert result["status"] == "committed"
    assert result["retained_outcomes"] == {
        "completed": 1,
        "retained_unknown": 1,
        "known_failure": 3,
    }
    record = revision.read(root / result["record"])
    archive = root / record["archive"]
    for relative in record["snapshots"]:
        assert (archive / "snapshots" / relative).read_bytes() == before[relative]
    for relative, content in before.items():
        if relative not in record["removed_pointers"] and relative != "campaign-state.json":
            assert (root / relative).read_bytes() == content
    for relative in record["removed_pointers"]:
        assert not (root / relative).exists()
    for attempt in record["attempts"]:
        marker = revision.read(root / attempt["directory"] / "superseded.json")
        assert marker["provider_cancellation_claimed"] is False
        assert marker["provider_status_at_revision"] == attempt["provider_status"]
        assert marker["old_generation_spec_sha256"] == record["old_generation_spec_sha256"]
    state = revision.read(root / "campaign-state.json")
    old_state = json.loads(before["campaign-state.json"])
    assert state["updated_unix"] == 42
    assert state["samples"][1] == old_state["samples"][1]
    assert state["counts"] == {
        "references": 6,
        "videos": 0,
        "candidate_reviews": 0,
        "candidate_inventories": 0,
        "selections": 0,
        "plans": 10,
    }
    assert all(
        c["video"] is c["review"] is c["inventory"] is None
        for c in state["samples"][0]["candidates"]
    )
    assert state["paused_for_input_revision"]["source_snapshot_unchanged"]
    history = revision.history(root, verify=True)
    assert history["superseded_candidate_output_count"] == 1
    assert history["superseded_attempt_count"] == 5
    assert not history["superseded_outputs_count_toward_current_2500"]


def test_active_controller_and_active_jobs_are_precondition_no_ops(tmp_path):
    root, kwargs = fixture(tmp_path)
    before = snapshot(root)
    with (root / "controller.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="active controller"):
            run(root, kwargs)
    assert snapshot(root) == before
    state = revision.read(root / "campaign-state.json")
    state["active_jobs"] = 1
    put(root / "campaign-state.json", state)
    before = snapshot(root)
    with pytest.raises(ValueError, match="active jobs"):
        run(root, kwargs)
    assert snapshot(root) == before


def test_duplicate_invocation_is_idempotent_and_never_clears_new_inputs(tmp_path):
    root, kwargs = fixture(tmp_path)
    result = run(root, kwargs)
    before = snapshot(root)
    assert run(root, kwargs)["idempotent"] is True
    assert snapshot(root) == before
    # A retry of revision001 after new inputs have been frozen must not remove them.
    put(root / "generation-specs/G-131/00003.json", {"new": "frozen inputs"})
    put(root / "selections/G-131/00003.json", {"new": "reference"})
    put(root / "plans/G-131/00003/attempt-01/reviewed-plan.json", {"events": "corrected timing"})
    before = snapshot(root)
    assert run(root, kwargs)["idempotent"] is True
    assert snapshot(root) == before
    assert revision.read(root / result["record"])["old_plan_sha256"]
    revision.history(root, verify=True)
    with pytest.raises(ValueError, match="different operation"):
        run(
            root,
            {**kwargs, "input_change": "A different input correction should use a new revision."},
        )


@pytest.mark.parametrize("failure_at", ["marker", "pointer", "state", "publication"])
def test_local_failure_rolls_back_pointers_markers_and_state(tmp_path, monkeypatch, failure_at):
    root, kwargs = fixture(tmp_path)
    before = snapshot(root)
    original_exclusive, original_unlink = revision.exclusive, Path.unlink
    original_atomic, original_index = revision.atomic, revision._index
    hit = False

    def fail_once(kind):
        nonlocal hit
        if failure_at == kind and not hit:
            hit = True
            raise OSError("injected storage failure")

    def exclusive(path, value):
        if "seed-303" in str(path):
            fail_once("marker")
        return original_exclusive(path, value)

    def unlink(path, *args, **kw):
        if path == root / "selections/G-131/00003.json":
            fail_once("pointer")
        return original_unlink(path, *args, **kw)

    def atomic(path, value):
        if path == root / "campaign-state.json":
            fail_once("state")
        return original_atomic(path, value)

    def index(*args):
        fail_once("publication")
        return original_index(*args)

    monkeypatch.setattr(revision, "exclusive", exclusive)
    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(revision, "atomic", atomic)
    monkeypatch.setattr(revision, "_index", index)
    with pytest.raises(OSError, match="injected"):
        run(root, kwargs)
    assert hit
    for relative, content in before.items():
        assert (root / relative).read_bytes() == content
    assert not list((root / "videos").rglob("superseded.json"))
    record_path = root / "revisions/G-131/00003/revision-001/revision.json"
    archived_sha = revision.sha(record_path)
    assert (
        revision.read(record_path.parent.with_name("revision-001-state.json"))["status"]
        == "rolled_back"
    )
    assert run(root, kwargs)["status"] == "committed"
    assert revision.sha(record_path) == archived_sha


def test_changed_archive_or_api_artifact_is_detected(tmp_path):
    root, kwargs = fixture(tmp_path)
    result = run(root, kwargs)
    record = revision.read(root / result["record"])
    archived = root / record["archive"] / "snapshots" / record["old_plan"]
    original = archived.read_bytes()
    archived.write_text("tampered")
    with pytest.raises(ValueError, match="snapshot changed"):
        run(root, kwargs)
    archived.write_bytes(original)
    (root / "videos/G-131/00003/seed-202/attempt-01/raw.mp4").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="artifact changed"):
        revision.history(root, verify=True)


def test_bad_evidence_input_hash_and_generic_reason_fail_before_mutation(tmp_path):
    root, kwargs = fixture(tmp_path)
    before = snapshot(root)
    with pytest.raises(ValueError, match="concrete"):
        run(root, {**kwargs, "reason": "retry"})
    assert snapshot(root) == before
    (root / "plans/G-131/00003/attempt-01/reviewed-plan.json").write_text("already modified")
    before = snapshot(root)
    with pytest.raises(ValueError, match="plan changed"):
        run(root, kwargs)
    assert snapshot(root) == before


def test_generated_segments_are_superseded_but_source_chunks_unchanged(tmp_path):
    root, kwargs = fixture(tmp_path)
    base = root / "segments/G-131/00003"
    put(base / "manifest.json", {"source_chunks": ["chunk-01.mp4"]})
    (base / "chunk-01.mp4").write_bytes(b"source chunk")
    directory = base / "seed-202/chunk-01/attempt-01"
    put(directory / "request.json", {"model": "google"})
    (directory / "raw.mp4").write_bytes(b"old generated segment")
    put(
        directory / "response.json",
        {"status": "completed", "output_sha256": revision.sha(directory / "raw.mp4")},
    )
    result = run(root, kwargs)
    assert result["superseded_attempts"] == 6
    assert (directory / "superseded.json").exists()
    assert (base / "chunk-01.mp4").read_bytes() == b"source chunk"
    assert revision.read(base / "manifest.json") == {"source_chunks": ["chunk-01.mp4"]}
    history = revision.history(root, verify=True)
    assert history["superseded_candidate_output_count"] == 1
    assert history["superseded_segment_output_count"] == 1
    assert revision.read(root / "campaign-state.json")["counts"]["videos"] == 0


def test_recovery_finishes_a_partially_applied_revision(tmp_path, monkeypatch):
    root, kwargs = fixture(tmp_path)
    original_index = revision._index

    def fail(*_):
        raise OSError("stop before publication")

    monkeypatch.setattr(revision, "_index", fail)
    with pytest.raises(OSError):
        run(root, kwargs)
    monkeypatch.setattr(revision, "_index", original_index)
    record = revision.read(root / "revisions/G-131/00003/revision-001/revision.json")
    # Emulate an abrupt process exit after some markers and pointer removal, before commit.
    for attempt in record["attempts"][:2]:
        put(root / attempt["directory"] / "superseded.json", revision.marker_for(record, attempt))
    (root / record["removed_pointers"][0]).unlink()
    state = revision.read(root / record["state_path"])
    state["status"] = "applying"
    put(root / record["state_path"], state)
    assert run(root, kwargs)["status"] == "committed"
    assert revision.history(root, verify=True)["superseded_attempt_count"] == 5


def test_gallery_retains_old_video_separately_from_current_candidates(tmp_path):
    from scripts.natural_omni import campaign_report

    root, kwargs = fixture(tmp_path)
    manifest = revision.read(root / "manifest.json")
    manifest["samples"][0].update(
        task="robot collection",
        source_prefix="split/G-131/00003",
        natural_domain={"title": "Cleaning robot", "scene": "A tiled home"},
    )
    put(root / "manifest.json", manifest)
    run(root, kwargs)
    campaign_report.report(root)
    page = (root / "families/G-131.html").read_text()
    assert "Sample 00003 · 0/5 videos" in page
    assert "Superseded attempts — retained history" in page
    assert "Superseded seed 202 · attempt 1" in page
    assert "Input revision 001" in page
    assert "retained_unknown" in page
    assert "Unchanged original response" in page
    assert "Paused for input revision" in (root / "index.html").read_text()
    assert "videos/G-131/00003/seed-202/attempt-01/raw.mp4" in page
    assert "Best available: seed 202" not in page
    assert campaign_report.report(root)["family_pages_written"] == 0


def test_idle_persistent_request_lock_is_preserved_and_recorded(tmp_path):
    root, kwargs = fixture(tmp_path)
    path = root / "videos/G-131/00003/seed-101/attempt-01/request.lock"
    path.write_bytes(b"persistent client lock bytes")
    original_hash = revision.sha(path)
    result = run(root, kwargs)
    record = revision.read(root / result["record"])
    attempt = next(a for a in record["attempts"] if a["seed"] == 101)
    assert attempt["files"][str(path.relative_to(root))] == {
        "sha256": original_hash,
        "bytes": len(b"persistent client lock bytes"),
        "inactive_request_lock_verified": True,
    }
    assert path.read_bytes() == b"persistent client lock bytes"
    revision.history(root, verify=True)


def test_held_persistent_request_lock_blocks_revision_without_mutation(tmp_path):
    root, kwargs = fixture(tmp_path)
    path = root / "videos/G-131/00003/seed-101/attempt-01/request.lock"
    path.write_bytes(b"")
    before = snapshot(root)
    with path.open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="request.lock is held"):
            run(root, kwargs)
    assert snapshot(root) == before
    assert not (root / "revisions").exists()
    assert run(root, kwargs)["status"] == "committed"


@pytest.mark.parametrize("filename", ["another.lock", "request.lock.tmp", "nested/request.lock"])
def test_unexpected_temporary_or_lock_files_remain_rejected(tmp_path, filename):
    root, kwargs = fixture(tmp_path)
    path = root / "videos/G-131/00003/seed-101/attempt-01" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    before = snapshot(root)
    with pytest.raises(ValueError, match="temporary/lock file"):
        run(root, kwargs)
    assert snapshot(root) == before
