#!/usr/bin/env python3
"""Submit finite CPU validation jobs as a GPU job publishes candidates."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import cluster

RUNTIME = r"""set -euo pipefail
python -m pip install --disable-pip-version-check -q \
  numpy==1.26.4 opencv-python-headless==4.10.0.84 Pillow==11.0.0 scipy==1.14.1 PyYAML==6.0.2
python - <<'UNPACK'
import hashlib, os, pathlib, tarfile
source = pathlib.Path(os.environ['BN2500_BUNDLE'])
expected = os.environ['BN2500_BUNDLE_SHA256']
content = source.read_bytes()
assert hashlib.sha256(content).hexdigest() == expected, 'Source bundle hash mismatch'
with tarfile.open(source) as archive:
    for member in archive.getmembers():
        path = pathlib.PurePosixPath(member.name)
        assert not path.is_absolute() and '..' not in path.parts
        assert member.isfile() or member.isdir()
    archive.extractall('/tmp/source')
UNPACK
exec python -u /tmp/source/scripts/blender_natural_2500/finalize.py \
  --campaign-root "$BN2500_ROOT" --bundle-id "$BN2500_BUNDLE_SHA256" \
  --scratch /tmp/verify --shard-index "$JOB_COMPLETION_INDEX" --shards "$BN2500_SHARDS"
"""


def manifest(bundle: str, name: str, keys: list[str], shards: int = 2) -> dict:
    """Build finite CPU jobs with equal requests and limits, without GPU placement."""
    cluster.digest(bundle)
    if not keys or any(len(k.split("/")) != 3 or ".." in k or k.startswith("/") for k in keys):
        raise ValueError("Invalid verification queue")
    shards = min(shards, len(keys))
    result = cluster.job_manifest(bundle, "full", name=name, parallelism=shards, shards=shards)
    spec = result["spec"]
    # A preempted CPU pod may retry once; publication is idempotent and hash-checked.
    spec.update(backoffLimitPerIndex=1, activeDeadlineSeconds=21600)
    result["metadata"]["labels"]["bn2500-role"] = "verify"
    template = spec["template"]
    template["metadata"]["labels"]["bn2500-role"] = "verify"
    pod = template["spec"]
    pod.pop("affinity")
    pod["volumes"] = [v for v in pod["volumes"] if v["name"] == "outputs"]
    container = pod["containers"][0]
    container.update(
        name="verify", image="python:3.11-slim-bookworm", command=["bash", "-c", RUNTIME]
    )
    container["resources"] = {
        k: {"cpu": "500m", "memory": "2Gi", "ephemeral-storage": "4Gi"}
        for k in ["requests", "limits"]
    }
    container["volumeMounts"] = [v for v in container["volumeMounts"] if v["name"] == "outputs"]
    keep = {
        "BN2500_ROOT",
        "BN2500_BUNDLE",
        "BN2500_BUNDLE_SHA256",
        "BN2500_SHARDS",
        "POD_NAME",
        "JOB_COMPLETION_INDEX",
        "PYTHONUNBUFFERED",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
    }
    container["env"] = [e for e in container["env"] if e["name"] in keep]
    container["env"].append({"name": "BN2500_SELECT_UNITS", "value": ",".join(keys)})
    return result


def kubectl(*args: str) -> str:
    return subprocess.check_output(cluster.kubectl(*args), text=True, timeout=60)


def terminal(job: dict) -> bool:
    return any(
        c["type"] in {"Complete", "Failed"} and c["status"] == "True"
        for c in job.get("status", {}).get("conditions", [])
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-job", required=True, action="append")
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    state_file = args.output / "supervisor.json"
    state = (
        json.loads(state_file.read_text())
        if state_file.exists()
        else {"submitted": [], "jobs": [], "active": None}
    )
    deadline = time.time() + 172800
    while time.time() < deadline:
        try:
            renders = [
                json.loads(kubectl("get", "job", name, "-o", "json")) for name in args.render_job
            ]
            if state["active"]:
                check = json.loads(kubectl("get", "job", state["active"], "-o", "json"))
                if terminal(check):
                    state["jobs"][-1]["status"] = check["status"]
                    logs = kubectl(
                        "logs",
                        "-l",
                        f"job-name={state['active']}",
                        "--all-containers=true",
                        "--tail=-1",
                        "--prefix=true",
                    )
                    (args.output / f"{state['active']}.log").write_text(logs)
                    print("CPU_JOB_FINISHED", state["active"], flush=True)
                    state["active"] = None
            logs = "\n".join(
                kubectl("logs", "-l", f"job-name={name}", "--all-containers=true", "--tail=-1")
                for name in args.render_job
            )
            ready = sorted(
                {
                    line.split()[1]
                    for line in logs.splitlines()
                    if line.startswith("AWAITING_CPU_VERIFICATION ")
                }
            )
            pending = [k for k in ready if k not in state["submitted"]]
            if pending and not state["active"]:
                name = f"{args.prefix}-{len(state['jobs']):03d}"
                path = args.output / f"{name}.json"
                path.write_text(
                    json.dumps(manifest(args.bundle_id, name, pending), indent=2) + "\n"
                )
                kubectl("apply", "-f", str(path))
                state["submitted"].extend(pending)
                state["active"] = name
                state["jobs"].append({"name": name, "keys": pending})
                print("CPU_JOB_STARTED", name, len(pending), flush=True)
            state["updated_unix"] = time.time()
            temp = state_file.with_suffix(".tmp")
            temp.write_text(json.dumps(state, indent=2) + "\n")
            temp.replace(state_file)
            if all(terminal(render) for render in renders) and not state["active"] and not pending:
                print(
                    "DRAINED",
                    len(state["submitted"]),
                    "candidates; inspect CPU logs for verified/failed counts",
                    flush=True,
                )
                return
        except (subprocess.SubprocessError, ValueError, KeyError) as exc:
            print("POLL_ERROR", str(exc), flush=True)
        time.sleep(30)
    raise RuntimeError("Supervisor deadline exceeded")


if __name__ == "__main__":
    main()
