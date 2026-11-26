"""Re-render G-206 samples whose birdhouse was missing, on Nautilus, from the frozen bundle.

The published G-206 clips come from frozen bundle a2e8da56… (entrypoint
`render_pilot.py`, card G-206-S1, scene `scene_g206`). This packages that exact tarball
member-for-member and replaces only the `input/G-206/<sample>/input.json` files that
`recover_g206_polygons.py` repaired (`outputs/g206-rerender-20260925/input`). The scene
code, cards and every other family's input stay byte-identical. The concurrent sessions'
working-tree edits under scripts/pilot_real are never shipped.

Isolation from the other sessions:

* PVC I/O goes through a dedicated `g206-rerender-helper` pod, never
  `cluster.ensure_pod()`, which deletes and recreates the shared `pilot-real-stage`;
* outputs land under `/outputs/g206-rerender-20260925/<mode>/G-206-S1/<sample>/`;
* the worker is `cluster.RUNTIME` (Blender 4.3.2 GPU, a <=48 GiB non-A100 check, libx264
  crf 17 yuv420p +faststart at native fps, full-decode check), with only the output
  root changed and the unused 768 px web copy dropped;
* affinity is the permitted-GPU list of `k8s/selected-renders/selected-correction-r1.json`
  plus review_batch's host exclusions. No tolerations and no priorityClassName.

    uv run python scripts/pilot_real/submit_g206_rerender.py helper
    uv run python scripts/pilot_real/submit_g206_rerender.py submit --mode probe --tag p1
    uv run python scripts/pilot_real/submit_g206_rerender.py fetch --mode probe
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cluster  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/g206-rerender-20260925"
REMOTE = "/outputs/g206-rerender-20260925"
HELPER = "g206-rerender-helper"
FROZEN_SHA = "a2e8da568d824ba6feb30549d6216bf27522096108a0f8796775ce4039cbc75b"
FROZEN_TAR = ROOT / f"outputs/natural-eval/hf-8fe736e/rendering/bundles/{FROZEN_SHA}.tar.gz"
K = cluster.K


def helper() -> None:
    """Start the G-206-only PVC helper pod (1 CPU, no GPU) if it is not already running."""
    phase = subprocess.run(
        [*K, "get", "pod", HELPER, "-o", "jsonpath={.status.phase}"],
        capture_output=True,
        text=True,
    ).stdout
    if phase == "Running":
        return
    spec = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "name": HELPER,
            "namespace": "svcl-self-improve",
            "labels": {"family": "G-206"},
        },
        "spec": {
            "restartPolicy": "Never",
            "containers": [
                {
                    "name": "io",
                    "image": "python:3.11-slim",
                    "command": ["sleep", "20000"],
                    "resources": {
                        "requests": {"cpu": "500m", "memory": "1Gi"},
                        "limits": {"cpu": "600m", "memory": "1200Mi"},
                    },
                    "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                }
            ],
            "volumes": [
                {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
            ],
        },
    }
    path = RUN / "cluster/helper-pod.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec, indent=2) + "\n")
    if phase:
        # Only this session's own helper. A pod on a lost node sits in Unknown and a
        # graceful delete never returns, so force it.
        cluster.run(
            K + ["delete", "pod", HELPER, "--ignore-not-found", "--grace-period=0", "--force"]
        )
    cluster.run(K + ["apply", "-f", str(path)])
    cluster.run(K + ["wait", "--for=condition=Ready", f"pod/{HELPER}", "--timeout=180s"])


def stage() -> dict:
    """Copy the frozen bundle, swapping in the repaired G-206 inputs, and upload it.

    Returns:
        Bundle info: sha256, PVC path, size, and the replaced members with their hashes.
    """
    data = FROZEN_TAR.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FROZEN_SHA
    repaired = {
        f"input/G-206/{p.parent.name}/input.json": p.read_bytes()
        for p in sorted((RUN / "input/G-206").glob("*/input.json"))
    }
    assert repaired, "run recover_g206_polygons.py first"
    tar = RUN / "cluster/bundle.tar.gz"
    tar.parent.mkdir(parents=True, exist_ok=True)
    replaced = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as src, tarfile.open(tar, "w:gz") as dst:
        for member in src.getmembers():
            payload = src.extractfile(member).read() if member.isfile() else None
            if member.name in repaired:
                old = hashlib.sha256(payload).hexdigest()
                payload = repaired[member.name]
                member.size = len(payload)
                replaced[member.name] = dict(old=old, new=hashlib.sha256(payload).hexdigest())
            dst.addfile(member, io.BytesIO(payload) if payload is not None else None)
    assert set(replaced) == set(repaired), (sorted(replaced), sorted(repaired))
    sha = hashlib.sha256(tar.read_bytes()).hexdigest()
    dest = f"{REMOTE}/source/{sha}"
    cluster.run(K + ["exec", HELPER, "--", "mkdir", "-p", dest])
    cluster.run(K + ["cp", str(tar), f"{HELPER}:{dest}/bundle.tar.gz"])
    remote_sha = subprocess.check_output(
        [*K, "exec", HELPER, "--", "sha256sum", f"{dest}/bundle.tar.gz"], text=True
    ).split()[0]
    assert remote_sha == sha, (remote_sha, sha)
    info = dict(
        sha256=sha,
        path=f"{dest}/bundle.tar.gz",
        bytes=tar.stat().st_size,
        frozen_from=FROZEN_SHA,
        replaced=replaced,
    )
    (RUN / "cluster/bundle.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


def runtime() -> str:
    """Return cluster.RUNTIME with the output root moved and the web copy dropped."""
    text = cluster.RUNTIME.replace("/outputs/pilot-real-20260921", REMOTE)
    assert REMOTE in text and "/outputs/pilot-real-20260921" not in text
    return "\n".join(line for line in text.splitlines() if "str(out/'web.mp4')" not in line)


def submit(mode: str, samples: list[str], spp: int, tag: str) -> None:
    """Submit one Indexed Job, one GPU worker per sample."""
    helper()
    info = stage()
    units = [["G-206-S1", "G-206", s] for s in samples]
    for s in samples:
        assert f"input/G-206/{s}/input.json" in info["replaced"], (s, "no repaired input")
    base = json.loads((ROOT / "k8s/selected-renders/selected-correction-r1.json").read_text())
    affinity = json.loads(json.dumps(base["spec"]["template"]["spec"]["affinity"]))
    for term in affinity["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][
        "nodeSelectorTerms"
    ]:
        term["matchExpressions"].append(
            dict(
                key="kubernetes.io/hostname",
                operator="NotIn",
                values=[
                    "k8s-haosu-22.sdsc.optiputer.net",
                    "gpn-fiona-mizzou-8.rnet.missouri.edu",
                    "hcc-nrp-shor-c6017.unl.edu",
                ],
            )
        )
    name = f"g206-rerender-20260925-{mode}-{tag}"
    env = dict(
        BUNDLE=info["path"],
        BUNDLE_SHA=info["sha256"],
        ASSET_SHA=cluster.ASSET_SHA,
        UNITS=json.dumps(units),
        MODE=mode,
        SIZE="1024",
        SPP=str(spp),
        WORKER_SHARDS=str(len(units)),
        NVIDIA_DRIVER_CAPABILITIES="compute,utility,graphics",
    )
    labels = {"app": "pilot-real", "mode": mode, "family": "G-206"}
    pod = {
        "restartPolicy": "Never",
        "affinity": affinity,
        "containers": [
            {
                "name": "render",
                "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                "command": ["bash", "-lc", runtime()],
                "env": [{"name": k, "value": v} for k, v in env.items()],
                "resources": {
                    "requests": {
                        "cpu": "4",
                        "memory": "3Gi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "6Gi",
                    },
                    # NRP policy: every limit within 20% of its request.
                    "limits": {
                        "cpu": "4",
                        "memory": "3600Mi",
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
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": name, "namespace": "svcl-self-improve", "labels": labels},
        "spec": {
            "completionMode": "Indexed",
            "completions": len(units),
            "parallelism": len(units),
            "backoffLimitPerIndex": 0,
            "maxFailedIndexes": len(units),
            "activeDeadlineSeconds": 7200,
            "ttlSecondsAfterFinished": 86400,
            "template": {"metadata": {"labels": labels}, "spec": pod},
        },
    }
    text = json.dumps(job)
    assert "toleration" not in text and "priorityClassName" not in text
    path = ROOT / "k8s/pilot-real" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, indent=2) + "\n")
    cluster.run(K + ["apply", "-f", str(path)])
    print(name, info["sha256"], path)


def fetch(mode: str) -> None:
    """Pull finished outputs off the PVC and package them under RUN/<mode-dir>/G-206/<s>."""
    helper()
    what = (
        "video.mp4",
        "render.json",
        "complete.json",
        "first.png",
        "middle.png",
        "last.png",
        "contact.jpg",
        "render.log",
    )
    patterns = " -o ".join(f"-name '{w}'" for w in what)
    cmd = (
        f"cd {REMOTE}/{mode} && find . -type f \\( {patterns} \\) -print0 | tar -czf - --null -T -"
    )
    raw = RUN / "cluster" / mode
    raw.mkdir(parents=True, exist_ok=True)
    tar = raw / "_fetch.tar.gz"
    with tar.open("wb") as fh:
        subprocess.run([*K, "exec", HELPER, "--", "sh", "-c", cmd], stdout=fh, check=True)
    subprocess.run(["tar", "-xzf", str(tar), "-C", str(raw)], check=True)
    tar.unlink()
    if mode != "videos":
        print("fetched probe outputs into", raw)
        return
    for folder in sorted((raw / "G-206-S1").glob("*")):
        if not (folder / "complete.json").exists():
            print("incomplete", folder.name)
            continue
        meta = json.loads((folder / "render.json").read_text())
        video = folder / "video.mp4"
        assert hashlib.sha256(video.read_bytes()).hexdigest() == meta["video_sha256"]
        out = RUN / "G-206" / folder.name
        out.mkdir(parents=True, exist_ok=True)
        for name in ("video.mp4", "render.json", "first.png", "last.png", "contact.jpg"):
            shutil.copy2(folder / name, out / name)
        print("packaged", folder.name, meta["video_sha256"][:12])


def main() -> None:
    """CLI: helper | submit | fetch."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["helper", "submit", "fetch"])
    ap.add_argument("--mode", choices=["probe", "videos"], default="probe")
    ap.add_argument("--samples", nargs="*", default=["00001", "00002"])
    ap.add_argument("--spp", type=int, default=96)
    ap.add_argument("--tag", default="r1", help="job-name suffix; one per submission")
    args = ap.parse_args()
    if args.action == "helper":
        helper()
    elif args.action == "submit":
        submit(args.mode, args.samples, args.spp, args.tag)
    else:
        fetch(args.mode)


if __name__ == "__main__":
    main()
