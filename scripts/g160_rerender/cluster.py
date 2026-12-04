"""Stage the G-160 re-render bundle and run it on the cluster with the round-4 runtime.

The pod-side script is the pilot-real RUNTIME exactly as committed at 7c407bb (the one that
rendered the published clips: same Blender 4.3.2 tarball, same design-asset tarball, same
CUDA Cycles call, same ffmpeg encode — libx264 crf 17, yuv420p, +faststart, native fps),
with ONE change: outputs go to /outputs/g160-rerender-20260925/<mode>/<design>/<sample>/
so the published render folders are never touched. Staging goes through the existing
`pilot-real-stage` pod (exec/cp only; it is never recreated or deleted here). Jobs use
the same affinity (generic <=48 GB GPUs, no A100), no tolerations, no priorityClassName.

    .venv/bin/python scripts/g160_rerender/cluster.py stage
    .venv/bin/python scripts/g160_rerender/cluster.py submit --mode probe
    .venv/bin/python scripts/g160_rerender/cluster.py fetch --mode probe
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "outputs/g160-rerender-20260925"
REMOTE = "/outputs/g160-rerender-20260925"
K = ["kubectl", "--context", "nautilus", "-n", "svcl-self-improve"]
POD = "pilot-real-stage"
ASSET_SHA = "edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa"
RUNTIME_COMMIT = "7c407bb"
DESIGN = "G-160-S1"


def run(a: list[str], **kw) -> subprocess.CompletedProcess:
    """subprocess.run with check=True."""
    return subprocess.run(a, check=True, **kw)


def runtime() -> str:
    """The committed pilot-real RUNTIME with only the output root redirected."""
    src = subprocess.check_output(
        ["git", "-C", str(REPO), "show", f"{RUNTIME_COMMIT}:scripts/pilot_real/cluster.py"],
        text=True,
    )
    tree = ast.parse(src)
    rt = next(
        n.value.value
        for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "RUNTIME"
    )
    old = "pathlib.Path('/outputs/pilot-real-20260921')/MODE/design/sid"
    assert rt.count(old) == 1
    return rt.replace(old, f"pathlib.Path('{REMOTE}')/MODE/design/sid")


def stage() -> dict:
    """Copy the patched bundle to the PVC under its sha256."""
    info = json.loads((OUT / "cluster/patched/bundle.json").read_text())
    dest = str(Path(info["path"]).parent)
    run(K + ["exec", POD, "--", "mkdir", "-p", dest])
    run(K + ["cp", str(OUT / "cluster/patched/bundle.tar.gz"), f"{POD}:{info['path']}"])
    got = subprocess.check_output(K + ["exec", POD, "--", "sha256sum", info["path"]], text=True)
    assert got.split()[0] == info["sha256"], got
    print("staged", info["path"])
    return info


def submit(mode: str, samples: list[str], name: str | None) -> None:
    """One Indexed Job, one sample per index, same pod spec as the round-4 renders."""
    info = json.loads((OUT / "cluster/patched/bundle.json").read_text())
    units = [[DESIGN, "G-160", s] for s in samples]
    base = json.loads((REPO / "k8s/selected-renders/selected-correction-r1.json").read_text())
    affinity = base["spec"]["template"]["spec"]["affinity"]
    name = name or f"g160-rerender-20260925-{mode}"
    pod = {
        "restartPolicy": "Never",
        "affinity": affinity,
        "containers": [
            {
                "name": "render",
                "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                "command": ["bash", "-lc", runtime()],
                "env": [
                    {"name": "BUNDLE", "value": info["path"]},
                    {"name": "BUNDLE_SHA", "value": info["sha256"]},
                    {"name": "ASSET_SHA", "value": ASSET_SHA},
                    {"name": "UNITS", "value": json.dumps(units)},
                    {"name": "MODE", "value": mode},
                    {"name": "SIZE", "value": "1024"},
                    {"name": "SPP", "value": "96"},
                    {"name": "WORKER_SHARDS", "value": str(len(units))},
                    {"name": "NVIDIA_DRIVER_CAPABILITIES", "value": "compute,utility,graphics"},
                ],
                "resources": {
                    "requests": {
                        "cpu": "1",
                        "memory": "2Gi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "6Gi",
                    },
                    "limits": {
                        "cpu": "1",
                        "memory": "2400Mi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "7Gi",
                    },
                },
                "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
            }
        ],
        "volumes": [
            {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
        ],
    }
    assert "tolerations" not in pod and "priorityClassName" not in pod
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": name,
            "namespace": "svcl-self-improve",
            "labels": {"app": "g160-rerender", "mode": mode},
        },
        "spec": {
            "completionMode": "Indexed",
            "completions": len(units),
            "parallelism": len(units),
            "backoffLimitPerIndex": 1,
            "maxFailedIndexes": len(units),
            "activeDeadlineSeconds": 7200,
            "ttlSecondsAfterFinished": 86400,
            "template": {
                "metadata": {"labels": {"app": "g160-rerender", "mode": mode}},
                "spec": pod,
            },
        },
    }
    p = REPO / "k8s/g160-rerender" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(job, indent=2))
    run(K + ["apply", "-f", str(p)])
    print(p)


def fetch(mode: str) -> None:
    """Pull the finished folders off the PVC in one tar stream."""
    dest = OUT / "cluster" / mode
    dest.mkdir(parents=True, exist_ok=True)
    tar = dest / "_fetch.tar.gz"
    cmd = f"cd {REMOTE}/{mode} && tar -czf - ."
    with tar.open("wb") as fh:
        rc = subprocess.call(K + ["exec", POD, "--", "sh", "-c", cmd], stdout=fh)
    assert rc == 0 and tar.stat().st_size > 100, rc
    run(["tar", "-xzf", str(tar), "-C", str(dest)])
    tar.unlink()
    print(sorted(str(p.relative_to(dest)) for p in dest.rglob("*.json")))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["stage", "submit", "fetch", "runtime"])
    ap.add_argument("--mode", default="probe", choices=["probe", "videos"])
    ap.add_argument("--samples", default=None)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    if a.action == "stage":
        stage()
    elif a.action == "runtime":
        print(runtime())
    elif a.action == "fetch":
        fetch(a.mode)
    else:
        info = json.loads((OUT / "cluster/patched/bundle.json").read_text())
        samples = a.samples.split(",") if a.samples else info["targets"]
        submit(a.mode, samples, a.name)


if __name__ == "__main__":
    main()
