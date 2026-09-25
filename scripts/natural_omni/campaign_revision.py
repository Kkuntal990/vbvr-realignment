"""Explicitly supersede one source's frozen inputs while retaining every API outcome.

No API calls. The controller must be stopped and drained. Immutable revision snapshots
precede marker/pointer mutations; a separate journal supports recovery and idempotence.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

VERSION = "campaign-input-revision-v1"
DEFAULT_ROOT = Path("outputs/natural-omni-500x5-v1")


def sha(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read(path: Path):
    return json.loads(path.read_text())


def encoded(value) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def sync_directory(path: Path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def safe(root: Path, relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Unsafe campaign-relative path: {relative}")
    target = root / path
    # Reject symlinks even within the root: revision evidence must have one stable owner.
    if any(part.is_symlink() for part in [target, *target.parents] if part != root.parent):
        raise ValueError(f"Symlink in revision evidence path: {relative}")
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Revision path escapes campaign root: {relative}")
    return target


def atomic(path: Path, value: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
        sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def exclusive(path: Path, value: bytes):
    """Never replace a pointer or marker created by another writer."""
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def stopped(root: Path):
    with (root / "controller.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Stop and drain the active controller before revising inputs") from exc
        state = root / "campaign-state.json"
        if state.exists() and read(state).get("active_jobs", 0):
            raise ValueError("Campaign state still records active jobs; drain before revision")
        yield


def outcome(response: dict, request_exists: bool) -> str:
    if response.get("status") == "completed":
        return "completed"
    if response.get("status") in {"failed", "error", "provider_response_without_usable_artifact"}:
        return "known_failure"
    if re.search(r"Google HTTP [45]\d\d:", str(response.get("error", ""))):
        return "known_failure"
    return "retained_unknown" if request_exists or response else "no_request_evidence"


@contextmanager
def inactive_request_lock(directory: Path):
    """The client retains request.lock after exit; inspect its lock without changing its bytes."""
    path = directory / "request.lock"
    if not path.exists():
        yield None
        return
    with path.open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                f"Request is still active; persistent request.lock is held: {path}"
            ) from exc
        yield path


def attempt_record(root: Path, directory: Path, seed: int) -> dict:
    # supersede holds controller.lock throughout; also rule out an orphaned active API worker.
    safe(root, str((directory / "request.lock").relative_to(root)))
    with inactive_request_lock(directory) as verified_request_lock:
        return _attempt_record(root, directory, seed, verified_request_lock)


def _attempt_record(
    root: Path, directory: Path, seed: int, verified_request_lock: Path | None
) -> dict:
    files = {}
    for path in sorted(directory.rglob("*")):
        relative = str(path.relative_to(root))
        safe(root, relative)
        if path.is_file():
            if path == verified_request_lock:
                files[relative] = {
                    "sha256": sha(path),
                    "bytes": path.stat().st_size,
                    "inactive_request_lock_verified": True,
                }
                continue
            if path.name.endswith((".tmp", ".lock")) or path.name.startswith("."):
                raise ValueError(
                    f"Attempt contains a temporary/lock file; inspect drain: {relative}"
                )
            files[relative] = {"sha256": sha(path), "bytes": path.stat().st_size}
    response_path = directory / "response.json"
    response = read(response_path) if response_path.exists() else {}
    media = directory / "raw.mp4"
    if response.get("status") == "completed" and (
        not media.is_file() or sha(media) != response.get("output_sha256")
    ):
        raise ValueError(f"Completed attempt has missing or changed media: {directory}")
    return {
        "directory": str(directory.relative_to(root)),
        "stage": "video_segment" if directory.relative_to(root).parts[0] == "segments" else "video",
        "chunk": int(directory.parent.name.split("-")[-1])
        if directory.parent.name.startswith("chunk-")
        else None,
        "seed": seed,
        "attempt": int(directory.name.split("-")[-1]),
        "provider_status": response.get("status"),
        "retained_outcome": outcome(response, (directory / "request.json").exists()),
        "request_sha256": response.get("request_sha256"),
        "response_sha256": sha(response_path) if response_path.exists() else None,
        "video": str(media.relative_to(root)) if media.exists() else None,
        "video_sha256": sha(media) if media.exists() else None,
        "previously_superseded": (directory / "superseded.json").exists(),
        "files": files,
    }


def marker_for(record: dict, attempt: dict) -> dict:
    return {
        "version": VERSION,
        "family": record["family"],
        "sample": record["sample"],
        "seed": attempt["seed"],
        "stage": attempt["stage"],
        "chunk": attempt["chunk"],
        "attempt": attempt["attempt"],
        "revision": record["revision"],
        "revision_record": record["record_path"],
        "operation_id": record["operation_id"],
        "reason": record["reason"],
        "input_change": record["input_change"],
        "evidence_sha256": record["evidence_sha256"],
        "old_generation_spec_sha256": record["old_generation_spec_sha256"],
        "provider_status_at_revision": attempt["provider_status"],
        "retained_outcome": attempt["retained_outcome"],
        "response_sha256_at_revision": attempt["response_sha256"],
        "video_sha256": attempt["video_sha256"],
        "current_candidate": False,
        "provider_cancellation_claimed": False,
    }


def verify_archive(root: Path, record: dict):
    archive = safe(root, record["archive"])
    for relative, info in record["snapshots"].items():
        copied = safe(root, str(archive.relative_to(root) / "snapshots" / relative))
        if not copied.is_file() or sha(copied) != info["sha256"]:
            raise ValueError(f"Immutable revision snapshot changed: {relative}")
    evidence = archive / "evidence" / record["evidence_name"]
    if not evidence.is_file() or sha(evidence) != record["evidence_sha256"]:
        raise ValueError("Immutable revision evidence changed")
    for relative, expected in record.get("replacements", {}).items():
        replacement = archive / "replacements" / relative
        if not replacement.is_file() or sha(replacement) != expected:
            raise ValueError(f"Immutable revision replacement changed: {relative}")


def _check_attempts(root: Path, record: dict, *, require_markers: bool):
    for attempt in record["attempts"]:
        for relative, info in attempt["files"].items():
            path = safe(root, relative)
            if not path.is_file() or sha(path) != info["sha256"]:
                raise ValueError(f"Retained attempt artifact changed: {relative}")
        marker = safe(root, attempt["directory"] + "/superseded.json")
        if attempt["previously_superseded"]:
            continue
        expected = encoded(marker_for(record, attempt))
        if marker.exists() and marker.read_bytes() != expected:
            raise ValueError(f"Conflicting superseded marker: {marker}")
        if require_markers and not marker.exists():
            raise ValueError(f"Missing superseded marker: {marker}")


def _index(root: Path, record: dict):
    path = root / "revisions/index.json"
    index = read(path) if path.exists() else {"version": VERSION, "revisions": []}
    entry = {
        "family": record["family"],
        "sample": record["sample"],
        "revision": record["revision"],
        "record": record["record_path"],
        "record_sha256": sha(safe(root, record["record_path"])),
        "state": record["state_path"],
    }
    prior = [e for e in index["revisions"] if e["record"] == entry["record"]]
    if prior and prior != [entry]:
        raise ValueError("Revision index conflicts with immutable archive")
    if not prior:
        index["revisions"].append(entry)
        index["revisions"].sort(key=lambda e: (e["family"], e["sample"], e["revision"]))
        atomic(path, encoded(index))


def _apply(root: Path, record: dict) -> dict:
    verify_archive(root, record)
    state_path = safe(root, record["state_path"])
    state = read(state_path) if state_path.exists() else {}
    record_sha = sha(safe(root, record["record_path"]))
    if state.get("record_sha256") and state["record_sha256"] != record_sha:
        raise ValueError("Immutable revision record changed since transaction preparation")
    _check_attempts(root, record, require_markers=state.get("status") == "committed")
    if state.get("status") == "committed":
        _index(root, record)
        return {**state, "idempotent": True}
    # Recovery may find a partially removed pointer, but it must never replace new inputs.
    for relative in record["removed_pointers"]:
        path = safe(root, relative)
        if path.exists() and sha(path) != record["snapshots"][relative]["sha256"]:
            raise ValueError(f"Current pointer changed since revision preparation: {relative}")
    for relative, replacement_sha in record.get("replacements", {}).items():
        path = safe(root, relative)
        if not path.is_file() or sha(path) not in {
            replacement_sha,
            record["snapshots"][relative]["sha256"],
        }:
            raise ValueError(f"Current state changed since revision preparation: {relative}")
    index_path = root / "revisions/index.json"
    index_before = index_path.read_bytes() if index_path.exists() else None
    atomic(
        state_path,
        encoded(
            {
                "operation_id": record["operation_id"],
                "status": "applying",
                "record_sha256": record_sha,
            }
        ),
    )
    try:
        for attempt in record["attempts"]:
            if attempt["previously_superseded"]:
                continue
            path = safe(root, attempt["directory"] + "/superseded.json")
            if not path.exists():
                exclusive(path, encoded(marker_for(record, attempt)))
        for relative in record["removed_pointers"]:
            path = safe(root, relative)
            if path.exists():
                path.unlink()
        for relative in record.get("replacements", {}):
            replacement = safe(root, record["archive"] + "/replacements/" + relative)
            atomic(safe(root, relative), replacement.read_bytes())
        _index(root, record)
        state = {
            "operation_id": record["operation_id"],
            "status": "committed",
            "record": record["record_path"],
            "record_sha256": sha(safe(root, record["record_path"])),
            "superseded_attempts": len(record["attempts"]),
            "retained_outcomes": dict(Counter(a["retained_outcome"] for a in record["attempts"])),
            "removed_pointers": record["removed_pointers"],
        }
        atomic(state_path, encoded(state))
        return {**state, "idempotent": False}
    except BaseException as failure:
        rollback_errors = []
        for relative in record["removed_pointers"]:
            try:
                path = safe(root, relative)
                expected = record["snapshots"][relative]["sha256"]
                if not path.exists():
                    archived = safe(root, record["archive"] + "/snapshots/" + relative)
                    exclusive(path, archived.read_bytes())
                if sha(path) != expected:
                    raise ValueError(f"Cannot restore changed current pointer: {relative}")
            except Exception as exc:
                rollback_errors.append(str(exc))
        for relative, replacement_sha in record.get("replacements", {}).items():
            try:
                path = safe(root, relative)
                current = sha(path) if path.exists() else None
                original = record["snapshots"][relative]["sha256"]
                if current != original:
                    if current != replacement_sha:
                        raise ValueError(f"Cannot roll back changed state: {relative}")
                    archived = safe(root, record["archive"] + "/snapshots/" + relative)
                    atomic(path, archived.read_bytes())
            except Exception as exc:
                rollback_errors.append(str(exc))
        for attempt in record["attempts"]:
            if attempt["previously_superseded"]:
                continue
            try:
                path = safe(root, attempt["directory"] + "/superseded.json")
                if path.exists():
                    if path.read_bytes() != encoded(marker_for(record, attempt)):
                        raise ValueError(f"Cannot roll back conflicting marker: {path}")
                    path.unlink()
            except Exception as exc:
                rollback_errors.append(str(exc))
        try:
            if index_before is None:
                index_path.unlink(missing_ok=True)
            else:
                atomic(index_path, index_before)
        except Exception as exc:
            rollback_errors.append(str(exc))
        atomic(
            state_path,
            encoded(
                {
                    "operation_id": record["operation_id"],
                    "status": "rollback_failed" if rollback_errors else "rolled_back",
                    "record_sha256": record_sha,
                    "error": str(failure),
                    "rollback_errors": rollback_errors,
                }
            ),
        )
        if rollback_errors:
            raise RuntimeError(
                f"Revision failed and requires recovery: {rollback_errors}"
            ) from failure
        raise


def cleared_state(root: Path, family: str, number: str, revision: int, record_path: str) -> dict:
    state = read(root / "campaign-state.json")
    matching = [
        e for e in state.get("samples", []) if (e["family"], e["sample"]) == (family, number)
    ]
    if len(matching) != 1:
        raise ValueError("Campaign state does not contain exactly one requested source")
    entry = matching[0]
    decrements = {
        "references": int(bool(entry.get("reference"))),
        "selections": int(bool(entry.get("selection"))),
    }
    for count, key in (
        ("videos", "video"),
        ("candidate_inventories", "inventory"),
        ("candidate_reviews", "review"),
    ):
        decrements[count] = sum(bool(c.get(key)) for c in entry.get("candidates", []))
        for candidate in entry.get("candidates", []):
            candidate[key] = None
    entry["reference"] = entry["selection"] = None
    for key, amount in decrements.items():
        if key in state.get("counts", {}):
            if type(state["counts"][key]) is not int or state["counts"][key] < amount:
                raise ValueError(f"Campaign count cannot be decremented consistently: {key}")
            state["counts"][key] -= amount
    state["active_jobs"] = 0
    state["paused_for_input_revision"] = {
        "family": family,
        "sample": number,
        "revision": revision,
        "revision_record": record_path,
        "annotated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "counts_decremented": decrements,
        "source_snapshot_unchanged": True,
        "other_source_entries_unchanged": True,
        "original_snapshot_updated_unix": state.get("updated_unix"),
        "policy": "Only this source's current pointers were cleared; "
        "other coverage is the prior snapshot.",
    }
    return state


def supersede(
    root: Path,
    family: str,
    number: str,
    *,
    revision: int,
    reason: str,
    input_change: str,
    evidence: Path,
) -> dict:
    root = root.resolve()
    if not re.fullmatch(r"[GO]-\d+", family) or not re.fullmatch(r"\d{5}", number):
        raise ValueError("Unsafe family/sample identifier")
    if type(revision) is not int or not 1 <= revision <= 999:
        raise ValueError("Revision number must be 1 through 999")
    if len(reason.strip()) < 20 or len(input_change.strip()) < 20:
        raise ValueError("A concrete defect reason and intended input correction are required")
    evidence = evidence.resolve()
    if not evidence.is_relative_to(root) or not evidence.is_file() or not evidence.stat().st_size:
        raise ValueError("Revision requires a nonempty evidence file within the campaign root")
    safe(root, str(evidence.relative_to(root)))
    with stopped(root):
        identity = {
            "family": family,
            "sample": number,
            "revision": revision,
            "reason": reason,
            "input_change": input_change,
            "evidence_sha256": sha(evidence),
        }
        operation = hashlib.sha256(encoded(identity)).hexdigest()
        archive_rel = f"revisions/{family}/{number}/revision-{revision:03d}"
        archive = safe(root, archive_rel)
        if archive.exists():
            record = read(archive / "revision.json")
            if record.get("operation_id") != operation:
                raise ValueError("Revision number already belongs to a different operation")
            return _apply(root, record)
        manifest = read(root / "manifest.json")
        samples = [s for s in manifest["samples"] if (s["family"], s["sample"]) == (family, number)]
        if len(samples) != 1:
            raise ValueError("Source is not uniquely present in the manifest")
        previous = sorted(archive.parent.glob("revision-*/revision.json"))
        if revision != len(previous) + 1:
            raise ValueError("Revision numbers must be consecutive, starting with 1")
        if any(
            read(p.parent.with_name(p.parent.name + "-state.json")).get("status") != "committed"
            for p in previous
        ):
            raise ValueError("Resolve earlier incomplete revisions before preparing another")
        spec_rel = f"generation-specs/{family}/{number}.json"
        selection_rel = f"selections/{family}/{number}.json"
        spec = read(safe(root, spec_rel))
        selection = read(safe(root, selection_rel))
        if (spec.get("family"), spec.get("sample")) != (family, number):
            raise ValueError("Frozen generation specification belongs to another source")
        if spec.get("seeds") != manifest["seeds"] or len(set(manifest["seeds"])) != 5:
            raise ValueError("Revision must preserve the same five requested seeds")
        if not spec.get("same_reference_and_prompt_across_seeds"):
            raise ValueError("Original specification does not enforce shared five-seed inputs")
        if spec["reference"] != selection["image_attempt"] + "/reference.png":
            raise ValueError("Frozen specification and selected reference disagree")
        copied = [spec_rel, selection_rel, spec["plan"], spec["reference"], "campaign-state.json"]
        replacement = encoded(
            cleared_state(root, family, number, revision, archive_rel + "/revision.json")
        )
        pointers = [spec_rel, selection_rel]
        best = f"best-of-five/{family}/{number}.json"
        if safe(root, best).exists():
            copied.append(best)
            pointers.append(best)
        snapshots = {}
        for relative in copied:
            path = safe(root, relative)
            snapshots[relative] = {"sha256": sha(path), "bytes": path.stat().st_size}
        if snapshots[spec["plan"]]["sha256"] != spec["plan_sha256"]:
            raise ValueError("Frozen source plan changed before revision archival")
        if snapshots[spec["reference"]]["sha256"] != spec["reference_sha256"]:
            raise ValueError("Frozen natural reference changed before revision archival")
        if selection["reference_sha256"] != spec["reference_sha256"]:
            raise ValueError("Selected reference checksum disagrees with frozen specification")
        attempts = []
        for directory in sorted((root / "videos" / family / number).glob("seed-*/attempt-*")):
            if not directory.is_dir() or not re.fullmatch(r"attempt-\d+", directory.name):
                raise ValueError(f"Invalid attempt directory: {directory}")
            if not re.fullmatch(r"seed-\d+", directory.parent.name):
                raise ValueError(f"Invalid seed directory: {directory.parent}")
            seed = int(directory.parent.name.split("-")[-1])
            if seed not in manifest["seeds"]:
                raise ValueError("Existing attempt uses a seed outside the frozen five")
            attempts.append(attempt_record(root, directory, seed))
        for directory in sorted(
            (root / "segments" / family / number).glob("seed-*/chunk-*/attempt-*")
        ):
            if (
                not directory.is_dir()
                or not re.fullmatch(r"attempt-\d+", directory.name)
                or not re.fullmatch(r"chunk-\d+", directory.parent.name)
                or not re.fullmatch(r"seed-\d+", directory.parent.parent.name)
            ):
                raise ValueError(f"Invalid segment attempt directory: {directory}")
            seed = int(directory.parent.parent.name.split("-")[-1])
            if seed not in manifest["seeds"]:
                raise ValueError("Existing segment uses a seed outside the frozen five")
            attempts.append(attempt_record(root, directory, seed))
        record = {
            "version": VERSION,
            **identity,
            "operation_id": operation,
            "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "archive": archive_rel,
            "record_path": archive_rel + "/revision.json",
            "state_path": archive_rel + "-state.json",
            "evidence_name": evidence.name,
            "evidence_original_path": str(evidence.relative_to(root)),
            "manifest_sha256": sha(root / "manifest.json"),
            "old_generation_spec_sha256": snapshots[spec_rel]["sha256"],
            "old_plan": spec["plan"],
            "old_plan_sha256": spec["plan_sha256"],
            "old_reference": spec["reference"],
            "old_reference_sha256": spec["reference_sha256"],
            "seeds": manifest["seeds"],
            "snapshots": snapshots,
            "replacements": {"campaign-state.json": hashlib.sha256(replacement).hexdigest()},
            "removed_pointers": pointers,
            "attempts": attempts,
            "policy": "Retain actual outcomes; explicit input revision "
            "never claims provider cancellation.",
            "next_generation_requires": "One newly frozen reference and plan "
            "shared across all five seeds.",
        }
        archive.parent.mkdir(parents=True, exist_ok=True)
        staging = archive.with_name(f".{archive.name}.{os.getpid()}.tmp")
        staging.mkdir()
        try:
            for relative in snapshots:
                target = staging / "snapshots" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(safe(root, relative), target)
                if sha(target) != snapshots[relative]["sha256"]:
                    raise ValueError("Input changed while preparing its immutable snapshot")
            (staging / "evidence").mkdir()
            shutil.copyfile(evidence, staging / "evidence" / evidence.name)
            if sha(staging / "evidence" / evidence.name) != identity["evidence_sha256"]:
                raise ValueError("Revision evidence changed during archival")
            (staging / "replacements").mkdir()
            (staging / "replacements/campaign-state.json").write_bytes(replacement)
            (staging / "revision.json").write_bytes(encoded(record))
            for path in staging.rglob("*"):
                if path.is_file():
                    with path.open("rb") as stream:
                        os.fsync(stream.fileno())
            for path in sorted(staging.rglob("*"), key=lambda p: len(p.parts), reverse=True):
                if path.is_dir():
                    sync_directory(path)
            sync_directory(staging)
            staging.rename(archive)
            sync_directory(archive.parent)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        return _apply(root, record)


def history(root: Path, *, verify=False) -> dict:
    """Read the small revision index; optionally verify all immutable delivery evidence."""
    root = root.resolve()
    index = root / "revisions/index.json"
    records = []
    if index.exists():
        for entry in read(index)["revisions"]:
            state_path = safe(root, entry["state"])
            if not state_path.exists() or read(state_path).get("status") != "committed":
                continue
            path = safe(root, entry["record"])
            if sha(path) != entry["record_sha256"]:
                raise ValueError("Immutable revision record differs from publication index")
            record = read(path)
            if verify:
                verify_archive(root, record)
                _check_attempts(root, record, require_markers=True)
            records.append(record)
    unique = {}
    for record in records:
        for attempt in record["attempts"]:
            unique.setdefault(
                attempt["directory"],
                {
                    **attempt,
                    "revision": record["revision"],
                    "family": record["family"],
                    "sample": record["sample"],
                    "revision_record": record["record_path"],
                },
            )
    return {
        "version": VERSION,
        "revisions": records,
        "superseded_attempts": list(unique.values()),
        "superseded_attempt_count": len(unique),
        "superseded_output_count": sum(bool(a["video"]) for a in unique.values()),
        "superseded_candidate_output_count": sum(
            bool(a["video"]) and a["stage"] == "video" for a in unique.values()
        ),
        "superseded_segment_output_count": sum(
            bool(a["video"]) and a["stage"] == "video_segment" for a in unique.values()
        ),
        "retained_outcomes": dict(Counter(a["retained_outcome"] for a in unique.values())),
        "superseded_outputs_count_toward_current_2500": False,
        "provider_cancellation_claimed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["supersede"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--family", required=True)
    parser.add_argument("--sample", required=True)
    parser.add_argument("--revision", type=int, required=True)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--input-change", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    result = supersede(
        args.root,
        args.family,
        args.sample,
        revision=args.revision,
        reason=args.reason,
        input_change=args.input_change,
        evidence=args.evidence,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
