"""Finite local controller: CPU preparation -> GPU smoke -> checked batch -> scores.

The operator records smoke inspection in smoke-checked-{arch}.json before batch
launch. This is an implementation test gate, not a new request for user permission.
Only the explicitly listed campaign Jobs may be created by this controller.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
import tarfile
import time
from pathlib import Path

NS = "svcl-self-improve"
REMOTE = "/outputs/natural-model-campaign-20261102"
APP = "natural-campaign-20261102"
STAGE = "natural-campaign-stage-20261102"


def kubectl(*args, **kwargs):
    return subprocess.run(["kubectl", "-n", NS, *args], check=True, timeout=120, **kwargs)


def get(kind, name):
    raw = kubectl(
        "get", kind, name, "--ignore-not-found", "-o", "json", capture_output=True, text=True
    ).stdout
    return json.loads(raw) if raw.strip() else None


def state(job):
    if job is None:
        return "absent"
    conditions = job.get("status", {}).get("conditions", [])
    if any(c["type"] == "Failed" and c["status"] == "True" for c in conditions):
        return "failed"
    if any(c["type"] == "Complete" and c["status"] == "True" for c in conditions):
        return "complete"
    return "running"


def validate_gpu_job(job):
    spec = job["spec"]["template"]["spec"]
    if job["kind"] != "Job" or job["metadata"]["namespace"] != NS:
        raise ValueError("campaign requires finite Jobs in its namespace")
    if not 0 < job["spec"]["activeDeadlineSeconds"] <= 86400 or job["spec"]["backoffLimit"] != 0:
        raise ValueError("unbounded or automatically retrying GPU job")
    if spec.get("tolerations") or spec.get("priorityClassName") or spec.get("nodeName"):
        raise ValueError("unexpected scheduling override")
    if spec["nodeSelector"]["nvidia.com/gpu.product"] != "NVIDIA-A100-SXM4-80GB":
        raise ValueError("GPU type differs from matched campaign")
    if len(spec["containers"]) != 1:
        raise ValueError("unexpected GPU sidecar")
    resources = spec["containers"][0]["resources"]
    if resources["requests"] != resources["limits"]:
        raise ValueError("requests/limits must match")
    if resources["requests"].get("nvidia.com/a100") != "1":
        raise ValueError("expected one A100 per independent worker")
    for key in ["cpu", "memory", "ephemeral-storage"]:
        if not resources["requests"].get(key):
            raise ValueError("missing bounded container resource")


def event(root, kind, **details):
    row = {"time": dt.datetime.now(dt.timezone.utc).isoformat(), "event": kind, **details}
    with (root / "controller-events.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


def collect(root, label, evalkit, scorer_python):
    """Transfer only this campaign's non-secret output tree using a CPU helper."""
    helper = get("pod", STAGE)
    pod_name = STAGE
    created = False
    if not helper or helper.get("status", {}).get("phase") != "Running":
        pod_name = "natural-collect-" + str(int(time.time()))
        pod = {
            "apiVersion": "v1",
            "kind": "Pod",
            "metadata": {"name": pod_name, "namespace": NS, "labels": {"app": APP}},
            "spec": {
                "restartPolicy": "Never",
                "activeDeadlineSeconds": 3600,
                "nodeSelector": {"topology.kubernetes.io/region": "us-west"},
                "containers": [
                    {
                        "name": "collect",
                        "image": "python:3.11-slim",
                        "command": ["sleep", "3600"],
                        "resources": {
                            k: {"cpu": "1", "memory": "2Gi", "ephemeral-storage": "2Gi"}
                            for k in ["requests", "limits"]
                        },
                        "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                    }
                ],
                "volumes": [
                    {
                        "name": "outputs",
                        "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"},
                    }
                ],
            },
        }
        kubectl("apply", "-f", "-", input=json.dumps(pod), text=True, capture_output=True)
        kubectl(
            "wait",
            "--for=condition=Ready",
            "pod/" + pod_name,
            "--timeout=110s",
            capture_output=True,
        )
        created = True
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = root / "collected" / (label + "-" + stamp)
    destination.mkdir(parents=True, exist_ok=True)
    try:
        archive = destination / "generation.tar.gz"
        exclude = []
        if label.startswith("smoke-"):
            other = "ltx" if label == "smoke-wan" else "wan"
            exclude = ["--exclude=" + other + "-*", "--exclude=natural-" + other + "-*"]
        with archive.open("wb") as out:
            subprocess.run(
                [
                    "kubectl",
                    "-n",
                    NS,
                    "exec",
                    pod_name,
                    "--",
                    "tar",
                    "-czf",
                    "-",
                    *exclude,
                    "-C",
                    REMOTE,
                    "generation",
                ],
                stdout=out,
                check=True,
                timeout=3600,
            )
        with tarfile.open(archive) as source:
            source.extractall(destination, filter="data")
    finally:
        if created:
            kubectl("delete", "pod", pod_name, "--wait=false", capture_output=True)
    command = [
        sys.executable,
        str(Path(__file__).with_name("score_natural_checkpoint_campaign.py")),
        "--inputs",
        str(root / "inputs"),
        "--source",
        str(root / "src"),
        "--generation",
        str(destination / "generation"),
        "--out",
        str(destination / "scores"),
        "--evalkit",
        str(evalkit),
        "--python",
        str(scorer_python),
        "--score",
    ]
    with (destination / "collection.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=7200)
    event(root, "collected_and_scored", snapshot=str(destination))
    (root / ("latest-" + label + ".json")).write_text(
        json.dumps({"snapshot": str(destination)}) + "\n"
    )
    return destination


def run(args):
    root = args.root.resolve()
    manifests = {}
    for arch in ["wan", "ltx"]:
        for phase, index in [("smoke", 0), ("batch", 0), ("batch", 1)]:
            p = args.manifests / f"{arch}-{phase}-{index}.json"
            raw = p.read_bytes()
            job = json.loads(raw)
            validate_gpu_job(job)
            manifests[(arch, phase, index)] = (p, hashlib.sha256(raw).hexdigest(), job)
    deadline = time.monotonic() + args.max_hours * 3600
    collected = set()
    root.mkdir(parents=True, exist_ok=True)
    event(root, "controller_started", max_hours=args.max_hours, gpu_concurrency_cap=4)
    while time.monotonic() < deadline:
        if (root / "STOP_CONTROLLER").exists():
            event(root, "operator_stopped_controller", running_jobs_unchanged=True)
            return
        current = {k: state(get("job", v[2]["metadata"]["name"])) for k, v in manifests.items()}
        preparation = {
            arch: state(get("job", f"natural-assets-{arch}-parallel-20261102"))
            for arch in ["wan", "ltx"]
        }
        runtime = state(get("job", "natural-runtime-wheels-20261102"))
        status = {
            "time": dt.datetime.now(dt.timezone.utc).isoformat(),
            "runtime": runtime,
            "assets": preparation,
            "jobs": {"/".join(map(str, k)): v for k, v in current.items()},
        }
        (root / "controller-status.json").write_text(json.dumps(status, indent=2) + "\n")
        active = sum(v == "running" for v in current.values())
        for arch in ["wan", "ltx"]:
            smoke = current[(arch, "smoke", 0)]
            launches = []
            if smoke == "absent" and runtime == preparation[arch] == "complete":
                launches = [(arch, "smoke", 0)]
            elif smoke == "complete":
                if arch not in collected:
                    collect(root, "smoke-" + arch, args.evalkit, args.python)
                    collected.add(arch)
                    event(root, "smoke_awaits_local_inspection", architecture=arch)
                gate = root / f"smoke-checked-{arch}.json"
                if gate.is_file():
                    check = json.loads(gate.read_text())
                    expected = manifests[(arch, "smoke", 0)][1]
                    if check.get("manifest_sha256") != expected or check.get("passed") is not True:
                        raise ValueError("stale or failed local smoke inspection")
                    launches = [
                        (arch, "batch", i)
                        for i in range(2)
                        if current[(arch, "batch", i)] == "absent"
                    ]
            for key in launches:
                if active >= 4:
                    break
                path, frozen_hash, job = manifests[key]
                if hashlib.sha256(path.read_bytes()).hexdigest() != frozen_hash:
                    raise ValueError("job manifest changed after controller startup")
                kubectl("apply", "-f", str(path), capture_output=True)
                active += 1
                event(root, "launched", job=job["metadata"]["name"], manifest_sha256=frozen_hash)
        terminal = all(
            current[(a, "batch", i)] in {"complete", "failed"}
            for a in ["wan", "ltx"]
            for i in range(2)
        )
        for key, (_, _, job) in manifests.items():
            if current[key] not in {"absent"}:
                with (root / "cluster" / (job["metadata"]["name"] + ".log")).open("w") as log:
                    subprocess.run(
                        [
                            "kubectl",
                            "-n",
                            NS,
                            "logs",
                            "job/" + job["metadata"]["name"],
                            "--tail=100",
                        ],
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        timeout=30,
                    )
        if terminal:
            collect(root, "final", args.evalkit, args.python)
            event(
                root,
                "campaign_jobs_finished",
                all_succeeded=all(
                    current[(a, "batch", i)] == "complete" for a in ["wan", "ltx"] for i in range(2)
                ),
            )
            return
        if (
            runtime == "failed"
            or any(v == "failed" for v in preparation.values())
            or any(current[(a, "smoke", 0)] == "failed" for a in ["wan", "ltx"])
        ):
            event(root, "preflight_failure_needs_inspection", status=status)
            return
        time.sleep(30)
    event(root, "controller_deadline_reached", running_jobs_unchanged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["root", "manifests", "evalkit", "python"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--max-hours", type=float, default=26)
    args = parser.parse_args()
    if not 0 < args.max_hours <= 30:
        parser.error("controller must have a finite deadline of at most 30 hours")
    try:
        run(args)
    except Exception as exc:
        event(args.root, "controller_error", error=f"{type(exc).__name__}: {exc}")
        raise


if __name__ == "__main__":
    main()
