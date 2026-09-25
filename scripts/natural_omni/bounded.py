"""Run one API worker with a wall-clock deadline and preserve unknown outcomes."""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
from pathlib import Path

from .client import write_json


def run(command: list[str], timeout: float, response: Path) -> int:
    """Stop the local process group on expiry; never retry or claim cancellation."""
    if timeout <= 0 or not command:
        raise ValueError("A positive timeout and worker command are required")
    process = subprocess.Popen(command, start_new_session=True)
    try:
        return process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        # Only modify the report after the worker has stopped writing it.
        record = json.loads(response.read_text()) if response.exists() else {}
        if record.get("status") != "completed":
            record.update(
                status="request_failed_or_unknown",
                local_deadline_seconds=timeout,
                error="Local wall-clock deadline expired. Provider outcome is unknown; "
                "local termination does not confirm server-side cancellation. "
                "Resume by interaction ID if present; do not automatically repeat POST.",
            )
            write_json(response, record)
        print(f"Local worker deadline reached after {timeout:g}s; no automatic retry.", flush=True)
        return 124


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=480)
    parser.add_argument("--response", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    raise SystemExit(run(command, args.timeout, args.response))


if __name__ == "__main__":
    main()
