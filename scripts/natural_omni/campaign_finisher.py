"""Wait without API credentials for complete current coverage, then run strict final delivery."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from . import campaign_delivery as delivery
from .campaign_report import file_hash, publication_review_identity, read, report, write_json

VERSION = "campaign-finisher-v2"
DEFAULT_ROOT = delivery.DEFAULT_ROOT


class FinisherAlreadyRunning(ValueError):
    pass


def lock_free(root: Path, name: str) -> bool:
    with (root / name).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True


def completion(root: Path) -> dict:
    """Readiness is only a trigger; the strict packager still checks all current evidence."""
    try:
        manifest = read(root / "manifest.json")
        state = read(root / "campaign-state.json")
        delivery.validate_coverage(manifest, state)
        if not lock_free(root, "controller.lock"):
            return {"status": "waiting", "reason": "controller_still_running"}
        return {
            "status": "ready",
            "manifest_sha256": file_hash(root / "manifest.json"),
            "state_sha256": file_hash(root / "campaign-state.json"),
            "counts": state["counts"],
        }
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return {"status": "waiting", "reason": "coverage_not_complete", "detail": str(exc)}


def archive_record(root: Path, ready: dict, *, check_bytes: bool) -> dict | None:
    """Recognize an already completed export only for the exact current manifest/state."""
    metadata = read(root / "delivery/archives.json")
    if (
        ready.get("status") != "ready"
        or not ready.get("manifest_sha256")
        or not ready.get("state_sha256")
        or metadata.get("manifest_sha256") != ready.get("manifest_sha256")
        or metadata.get("state_sha256") != ready.get("state_sha256")
        or metadata.get("selected_sources") != 500
        or metadata.get("current_seed_videos") != 2500
        or metadata.get("review_publication_identity") != publication_review_identity(root)
    ):
        return None
    for key, filename in (("selected", "selected-500.zip"), ("all_candidates", "all-2500.zip")):
        record = metadata.get(key, {})
        if record.get("path") != filename or record.get("zip_crc_passed") is not True:
            return None
        path = root / "delivery" / filename
        if not path.is_file() or path.stat().st_size != record.get("bytes"):
            return None
        if check_bytes:
            if file_hash(path) != record.get("sha256"):
                return None
            try:
                with zipfile.ZipFile(path) as archive:
                    if archive.testzip() is not None:
                        return None
            except zipfile.BadZipFile:
                return None
    return metadata


def publish_status(root: Path, status: dict, *, event=False):
    value = {
        "version": VERSION,
        "updated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "quality_certified": False,
        **status,
    }
    write_json(root / "delivery/finisher-status.json", value)
    if event:
        with (root / "delivery/finisher-events.jsonl").open("a") as stream:
            stream.write(json.dumps(value) + "\n")
    print(json.dumps(value), flush=True)
    return value


def run_package(root: Path, workers: int, timeout: float, stopping: list[bool]) -> dict:
    directory = root / "delivery"
    number = len(list(directory.glob("package-attempt-*.log"))) + 1
    log_path = directory / f"package-attempt-{number:03d}.log"
    command = [
        sys.executable,
        "-u",
        "-m",
        "scripts.natural_omni.campaign_delivery",
        "package",
        "--root",
        str(root),
        "--workers",
        str(workers),
    ]
    started, last_heartbeat = time.monotonic(), 0.0
    with log_path.open("x") as log:
        child = subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        status = {
            "status": "packaging",
            "pid": child.pid,
            "workers": workers,
            "log": str(log_path.relative_to(root)),
            "command": command,
        }
        publish_status(root, status, event=True)
        while child.poll() is None:
            elapsed = time.monotonic() - started
            if stopping[0] or elapsed >= timeout:
                # Only our new process group is signalled, including its own FFmpeg children.
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                return {
                    **status,
                    "status": "stopped" if stopping[0] else "failed",
                    "error": "Finisher stopped" if stopping[0] else "Packaging deadline exceeded",
                    "exit_code": child.returncode,
                    "elapsed_s": elapsed,
                }
            if elapsed - last_heartbeat >= 30:
                publish_status(root, {**status, "elapsed_s": round(elapsed, 1)})
                last_heartbeat = elapsed
            time.sleep(0.2)
    return {
        **status,
        "status": "packaged" if child.returncode == 0 else "failed",
        "exit_code": child.returncode,
        "elapsed_s": round(time.monotonic() - started, 1),
        **(
            {"error": "Strict verification or packaging failed; inspect the retained log."}
            if child.returncode
            else {}
        ),
    }


def final_report(root: Path, result: dict) -> dict:
    """A publication failure is visible and never changes archive integrity/acceptance claims."""
    try:
        result["final_gallery"] = report(root)
    except Exception as exc:
        result["final_gallery_error"] = str(exc)
        result["status"] = "failed"
        result["error"] = "Archives may be intact, but final gallery publication failed."
        publish_status(root, result, event=True)
    return result


def wait(root: Path, *, workers=4, interval=120.0, package_timeout=21600.0, max_polls=None) -> dict:
    if not 1 <= workers <= 16 or interval <= 0 or package_timeout <= 0:
        raise ValueError("Need 1–16 workers and positive polling/packaging bounds")
    if max_polls is not None and max_polls < 1:
        raise ValueError("Optional poll bound must be positive")
    root = root.resolve()
    (root / "delivery").mkdir(parents=True, exist_ok=True)
    stopping = [False]
    handlers = {
        sig: signal.signal(sig, lambda *_: stopping.__setitem__(0, True))
        for sig in (signal.SIGTERM, signal.SIGINT)
    }
    polls, prior_reason = 0, None
    try:
        with (root / "delivery/finisher.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise FinisherAlreadyRunning("Another finisher already owns this campaign") from exc
            while not stopping[0] and (max_polls is None or polls < max_polls):
                polls += 1
                ready = completion(root)
                if ready["status"] == "ready" and not lock_free(root, "publisher.lock"):
                    ready = {"status": "waiting", "reason": "publisher_final_update_pending"}
                if ready["status"] == "ready":
                    existing = archive_record(root, ready, check_bytes=True)
                    if existing:
                        result = publish_status(
                            root,
                            {
                                "status": "completed",
                                "already_packaged": True,
                                "archives": "delivery/archives.json",
                                "accepted_best_count": existing["accepted_best_count"],
                                "current_seed_videos": 2500,
                                "selected_sources": 500,
                            },
                            event=True,
                        )
                        return final_report(root, result)
                    try:
                        outcome = run_package(root, workers, package_timeout, stopping)
                        if outcome["status"] == "packaged":
                            # The child checks archive hashes and ZIP CRC before exiting zero.
                            current = completion(root)
                            archived = archive_record(root, current, check_bytes=False)
                            if current["status"] != "ready" or not archived:
                                raise ValueError(
                                    "Package metadata is missing or differs from current coverage"
                                )
                            outcome.update(
                                status="completed",
                                archives="delivery/archives.json",
                                accepted_best_count=archived["accepted_best_count"],
                                current_seed_videos=2500,
                                selected_sources=500,
                            )
                    except Exception as exc:
                        outcome = {
                            "status": "failed",
                            "error": str(exc),
                            "type": type(exc).__name__,
                        }
                    result = publish_status(root, outcome, event=True)
                    return final_report(root, result)
                reason = ready.get("reason")
                publish_status(root, {**ready, "poll": polls}, event=reason != prior_reason)
                prior_reason = reason
                if max_polls is not None and polls >= max_polls:
                    break
                deadline = time.monotonic() + interval
                while not stopping[0] and time.monotonic() < deadline:
                    time.sleep(min(0.5, deadline - time.monotonic()))
            return publish_status(
                root,
                {
                    "status": "stopped" if stopping[0] else "waiting",
                    "reason": "signal" if stopping[0] else "poll_limit",
                    "polls": polls,
                },
                event=True,
            )
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["wait"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--interval", type=float, default=120)
    parser.add_argument("--package-timeout", type=float, default=21600)
    parser.add_argument("--max-polls", type=int)
    args = parser.parse_args()
    try:
        result = wait(
            args.root,
            workers=args.workers,
            interval=args.interval,
            package_timeout=args.package_timeout,
            max_polls=args.max_polls,
        )
    except FinisherAlreadyRunning as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from None
    except Exception as exc:
        result = publish_status(
            args.root,
            {"status": "failed", "error": str(exc), "type": type(exc).__name__},
            event=True,
        )
        final_report(args.root, result)
    if result["status"] == "failed":
        raise SystemExit(1)
    if result["status"] != "completed":
        raise SystemExit(130 if result["status"] == "stopped" else 2)


if __name__ == "__main__":
    main()
