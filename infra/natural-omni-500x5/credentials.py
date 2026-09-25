"""Create this run's Google Secret through stdin; never prints credential material."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.natural_omni.client import api_key
    from scripts.natural_omni.credentials import read_credentials

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pool-file", type=Path, help="Private JSON file created by the key setup command"
    )
    parser.add_argument(
        "--replace", action="store_true", help="Explicitly replace the existing pool Secret"
    )
    args = parser.parse_args()
    name = "natural-omni-500x5-v1-google-pool" if args.pool_file else "natural-omni-500x5-v1-google"
    namespace = "svcl-self-improve"
    if args.replace and not args.pool_file:
        raise SystemExit("--replace is supported only for the separate pool Secret.")
    if args.pool_file:
        try:
            entries = read_credentials(args.pool_file)
        except (ValueError, OSError):
            raise SystemExit(
                "Invalid or unreadable private key file; no credentials uploaded."
            ) from None
        data = {
            "keys.json": json.dumps(
                {
                    "version": 1,
                    "keys": [
                        {"name": e.name, "project": e.project, "api_key": e.api_key}
                        for e in entries
                    ],
                }
            )
        }
    else:
        data = {"api-key": api_key()}
    probe = subprocess.run(
        ["kubectl", "-n", namespace, "get", "secret", name, "--ignore-not-found", "-o", "name"],
        capture_output=True,
        text=True,
        check=True,
    )
    exists = bool(probe.stdout.strip())
    if exists and not args.replace:
        raise SystemExit("Run secret already exists; refusing an implicit credential replacement.")
    payload = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": name,
            "namespace": namespace,
            "labels": {"app": "natural-omni", "run": "natural-omni-500x5-v1"},
        },
        "type": "Opaque",
        "stringData": data,
    }
    result = subprocess.run(
        ["kubectl", "replace" if exists else "create", "-f", "-"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        # Do not forward server/client diagnostics that could echo request data.
        raise SystemExit(f"Secret creation failed with exit code {result.returncode}.")
    print(f"Stored secret/{name} in {namespace}; credential values are not logged.")


if __name__ == "__main__":
    main()
