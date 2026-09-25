"""Run a campaign role inside existing allocated capacity, retaining lifecycle evidence."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["controller", "finisher"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--pod-uid", required=True)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--legacy-file", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if os.environ.get("POD_UID") != args.pod_uid:
        raise ValueError("Runtime belongs to a different host Pod")
    sys.path.insert(0, str(root.parent.parent))
    from scripts.natural_omni.client import write_json
    from scripts.natural_omni.credentials import read_credentials

    folder = root / "preflight/keypool-r5-handoff/runtime"
    folder.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEYS_FILE"):
        environment.pop(name, None)
    credentials = []
    if args.role == "controller":
        if not args.key_file or not args.legacy_file:
            raise ValueError("Controller requires its private credential files")
        for path in (args.key_file, args.legacy_file):
            if path.resolve().is_relative_to(root) or path.stat().st_mode & 0o077:
                raise ValueError("Credentials must be private and outside the served campaign")
        entries = read_credentials(args.key_file)
        expected = json.loads((root / "preflight/keypool-r5-deployment.json").read_text())
        if {e.identifier for e in entries} != set(expected["tested_credential_ids"]):
            raise ValueError("The installed keys differ from the five tested credentials")
        credentials = [e.provenance() for e in entries]
        environment["GOOGLE_API_KEYS_FILE"] = str(args.key_file)
        environment["GOOGLE_API_KEY"] = args.legacy_file.read_text().strip()
        module, options = "campaign", ["run", "--workers", "12"]
    else:
        if args.key_file or args.legacy_file:
            raise ValueError("Finisher must not receive credential paths")
        module, options = "campaign_finisher", [
            "wait", "--workers", "2", "--interval", "120", "--package-timeout", "21600",
        ]
    command = [sys.executable, "-u", "-m", f"scripts.natural_omni.{module}",
               *options, "--root", str(root)]
    with (folder / f"{args.role}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        child = subprocess.Popen(command, env=environment, cwd=root.parent.parent)
        stopping = [False]

        def stop(*_):
            stopping[0] = True
            if child.poll() is None:
                child.send_signal(signal.SIGTERM)

        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, stop)
        record = {
            "version": "coallocated-campaign-r5",
            "role": args.role,
            "pod_uid": args.pod_uid,
            "pod_name": os.environ.get("POD_NAME"),
            "supervisor_pid": os.getpid(),
            "child_pid": child.pid,
            "command": command,
            "credentials": credentials,
            "started_unix": time.time(),
            "automatic_restarts": 0,
        }
        while True:
            code = child.poll()
            write_json(folder / f"{args.role}.json", {
                **record, "updated_unix": time.time(), "exit_code": code,
                "status": "exited" if code is not None else
                          "draining" if stopping[0] else "running",
            })
            if code is not None:
                return code
            time.sleep(10)


if __name__ == "__main__":
    raise SystemExit(main())
