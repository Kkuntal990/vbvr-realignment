"""Credential-free gallery supervisor; publishing requires an explicit pod-specific handoff."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

DEFAULT_ROOT = Path("outputs/natural-omni-500x5-v1")
ACTIVATION = "preflight/gallery-p2-activation.json"
VERSION = "campaign-gallery-supervisor-p2"


def read(path: Path):
    return json.loads(path.read_text())


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_pod(pod_uid: str, pod_name: str):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,100}", pod_uid or "") or not re.fullmatch(
        r"[a-z0-9-]{1,253}", pod_name or ""
    ):
        raise ValueError("A concrete Kubernetes Pod UID and name are required")


def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(value, indent=2) + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def scoped(root: Path, relative: str) -> Path:
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("Handoff evidence must use a campaign-relative path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Handoff evidence escapes the campaign root")
    return path


@contextmanager
def available_publisher(root: Path):
    with (root / "publisher.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                "The previous publisher or packager still owns publisher.lock"
            ) from exc
        yield


def activate(root: Path, *, pod_uid: str, pod_name: str, drain_evidence: str) -> dict:
    root = root.resolve()
    validate_pod(pod_uid, pod_name)
    evidence_path = scoped(root, drain_evidence)
    evidence = read(evidence_path)
    run_id = read(root / "manifest.json").get("run_id", root.name)
    if evidence.get("run_id") != run_id or any(
        evidence.get(key) is not True
        for key in (
            "previous_publisher_stopped",
            "child_writers_drained",
            "publisher_lock_released",
        )
    ):
        raise ValueError("Handoff evidence must attest the previous publisher and children drained")
    if not evidence.get("previous_publisher_pod") or not isinstance(
        evidence.get("previous_publisher_pid"), int
    ):
        raise ValueError(
            "The exact previous publisher Pod and PID must be retained in the evidence"
        )
    identity = {
        "run_id": run_id,
        "pod_uid": pod_uid,
        "pod_name": pod_name,
        "drain_evidence": drain_evidence,
        "drain_evidence_sha256": sha(evidence_path),
    }
    operation_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    path = root / ACTIVATION
    if path.exists():
        current = read(path)
        if current.get("operation_id") != operation_id:
            raise ValueError(
                "A different gallery activation already exists; preserve it for review"
            )
        return {**current, "idempotent": True}
    with available_publisher(root):
        value = {
            "version": VERSION,
            **identity,
            "operation_id": operation_id,
            "activated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "publisher_enabled": True,
            "generation_controller_changed": False,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            with temporary.open("x") as stream:
                json.dump(value, stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temporary, path)  # Publish complete bytes without replacing a prior activation.
        finally:
            temporary.unlink(missing_ok=True)
    return {**value, "idempotent": False}


def activation(root: Path, pod_uid: str, pod_name: str) -> dict | None:
    path = root / ACTIVATION
    if not path.exists():
        return None
    value = read(path)
    if (value.get("pod_uid"), value.get("pod_name")) != (pod_uid, pod_name):
        return None
    if value.get("publisher_enabled") is not True:
        return None
    if value.get("version") != VERSION or value.get("run_id") != read(root / "manifest.json").get(
        "run_id", root.name
    ):
        raise ValueError("Publisher activation belongs to a different campaign or protocol")
    identity = {
        key: value[key]
        for key in ("run_id", "pod_uid", "pod_name", "drain_evidence", "drain_evidence_sha256")
    }
    if (
        value.get("operation_id")
        != hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    ):
        raise ValueError("Publisher activation identity changed")
    evidence = scoped(root, value["drain_evidence"])
    if sha(evidence) != value["drain_evidence_sha256"]:
        raise ValueError("Publisher handoff evidence changed after activation")
    return value


def http_ready(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2) as response:
            return response.status == 200
    except (OSError, ValueError):
        return False


def stop_owned(child: subprocess.Popen | None, grace: float):
    if child is None or child.poll() is not None:
        return
    # Only Popen children created in this supervisor's own process groups are signalled.
    try:
        child.terminate()
    except ProcessLookupError:
        return
    try:
        child.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=5)


def supervise(
    root: Path,
    *,
    pod_uid: str,
    pod_name: str,
    log_directory: Path,
    port=8783,
    lifetime=691140.0,
    poll_interval=1.0,
    activation_interval=10.0,
    heartbeat_interval=60.0,
    cleanup_grace=20.0,
) -> dict:
    if (
        not 1 <= port <= 65535
        or min(lifetime, poll_interval, activation_interval, heartbeat_interval) <= 0
    ):
        raise ValueError("Invalid gallery port or lifecycle bounds")
    validate_pod(pod_uid, pod_name)
    root, log_directory = root.resolve(), log_directory.resolve()
    log_directory.mkdir(parents=True, exist_ok=True)
    status_path = root / "delivery/gallery-supervisor" / (pod_uid + ".json")
    state = {
        "version": VERSION,
        "pod_uid": pod_uid,
        "pod_name": pod_name,
        "http_root": str(root),
        "port": port,
        "publisher_state": "awaiting_explicit_activation",
        "log_directory": str(log_directory),
        "generation_controller_changed": False,
    }
    stopping = [False]
    handlers = {
        sig: signal.signal(sig, lambda *_: stopping.__setitem__(0, True))
        for sig in (signal.SIGTERM, signal.SIGINT)
    }
    server = publisher = None
    opened_logs = []
    server_attempts = publisher_attempts = 0
    server_restart_at = publisher_restart_at = 0.0
    started = time.monotonic()
    last_activation = last_heartbeat = -float("inf")
    publisher_terminal = False
    acquired = False
    workspace = Path(__file__).resolve().parents[2]

    def emit(event=False):
        state["updated_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        state["elapsed_s"] = round(time.monotonic() - started, 3)
        atomic_json(status_path, state)
        if event:
            with (log_directory / "events.jsonl").open("a") as stream:
                stream.write(json.dumps(state) + "\n")
        print(json.dumps(state), flush=True)

    def spawn(label, command, attempt):
        path = log_directory / f"{label}-attempt-{attempt:03d}.log"
        log = path.open("a")
        opened_logs.append(log)
        child = subprocess.Popen(
            command,
            cwd=workspace,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        state[label + "_pid"] = child.pid
        state[label + "_command"] = command
        state[label + "_log"] = str(path)
        return child

    try:
        with (log_directory / "supervisor.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
            while not stopping[0] and time.monotonic() - started < lifetime:
                now = time.monotonic()
                if server is not None and server.poll() is not None:
                    state.update(server_state="exited", server_exit_code=server.returncode)
                    emit(event=True)
                    server = None
                    if server_attempts >= 4:
                        state.update(
                            status="failed", error="HTTP server exhausted three bounded restarts"
                        )
                        break
                    server_restart_at = now + min(2**server_attempts, 10)
                if server is None and now >= server_restart_at:
                    server_attempts += 1
                    server = spawn(
                        "server",
                        [
                            sys.executable,
                            "-u",
                            "-m",
                            "scripts.natural_omni.serve",
                            "--directory",
                            str(root),
                            "--port",
                            str(port),
                        ],
                        server_attempts,
                    )
                    state.update(status="serving", server_state="running")
                    emit(event=True)
                if publisher is not None and publisher.poll() is not None:
                    try:
                        publisher_status = (
                            read(root / "publisher-status.json")
                            if (root / "publisher-status.json").exists()
                            else {}
                        )
                    except (OSError, ValueError) as exc:
                        publisher_status = {}
                        state["publisher_note"] = f"Cannot read publisher exit status: {exc}"
                    completed = (
                        publisher.returncode == 0
                        and publisher_status.get("publisher_exit")
                        == "complete_coverage_and_controller_stopped"
                    )
                    state.update(
                        publisher_exit_code=publisher.returncode,
                        publisher_state="completed" if completed else "exited",
                        publisher_reported_completion=completed,
                    )
                    publisher_terminal = publisher.returncode == 0 or publisher_attempts >= 3
                    if publisher.returncode != 0 and publisher_terminal:
                        state["publisher_state"] = "failed"
                    publisher = None
                    publisher_restart_at = now + 10
                    emit(event=True)
                if (
                    publisher is None
                    and not publisher_terminal
                    and now >= publisher_restart_at
                    and now - last_activation >= activation_interval
                ):
                    last_activation = now
                    try:
                        authorized = activation(root, pod_uid, pod_name)
                        if authorized:
                            if not http_ready(port):
                                state["publisher_state"] = "waiting_for_http_readiness"
                            else:
                                with available_publisher(root):
                                    pass
                                publisher_attempts += 1
                                publisher = spawn(
                                    "publisher",
                                    [
                                        sys.executable,
                                        "-u",
                                        "-m",
                                        "scripts.natural_omni.campaign_report",
                                        "watch",
                                        "--root",
                                        str(root),
                                        "--registry",
                                        str(root / "domain-usage-registry.json"),
                                        "--interval",
                                        "120",
                                        "--tick-timeout",
                                        "300",
                                    ],
                                    publisher_attempts,
                                )
                                state.update(
                                    publisher_state="running",
                                    activation_operation=authorized["operation_id"],
                                )
                                emit(event=True)
                    except (ValueError, OSError, KeyError) as exc:
                        state.update(
                            publisher_state="waiting_for_safe_handoff", publisher_note=str(exc)
                        )
                if now - last_heartbeat >= heartbeat_interval:
                    emit()
                    last_heartbeat = now
                time.sleep(poll_interval)
            state.setdefault("status", "serving")
            if state["status"] != "failed":
                state.update(
                    status="stopped" if stopping[0] else "expired",
                    stop_reason="signal" if stopping[0] else "eight_day_lifetime_bound",
                )
    finally:
        stop_owned(publisher, cleanup_grace)
        stop_owned(server, min(cleanup_grace, 5))
        for log in opened_logs:
            log.close()
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
        if acquired:
            state["owned_children_stopped"] = True
            if server is not None:
                state.update(server_state="stopped", server_exit_code=server.returncode)
            if publisher is not None:
                state.update(publisher_state="stopped", publisher_exit_code=publisher.returncode)
            emit(event=True)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["serve", "activate"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--pod-uid", default=os.environ.get("POD_UID"))
    parser.add_argument("--pod-name", default=os.environ.get("POD_NAME"))
    parser.add_argument("--log-directory", type=Path)
    parser.add_argument("--drain-evidence")
    parser.add_argument("--port", type=int, default=8783)
    parser.add_argument("--lifetime", type=float, default=691140)
    args = parser.parse_args()
    if args.command == "activate":
        if not args.drain_evidence:
            parser.error("--drain-evidence is required for activation")
        result = activate(
            args.root,
            pod_uid=args.pod_uid or "",
            pod_name=args.pod_name or "",
            drain_evidence=args.drain_evidence,
        )
    else:
        if not args.log_directory:
            parser.error("--log-directory is required for serving")
        result = supervise(
            args.root,
            pod_uid=args.pod_uid,
            pod_name=args.pod_name,
            log_directory=args.log_directory,
            port=args.port,
            lifetime=args.lifetime,
        )
    print(json.dumps(result))
    if result.get("status") == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
