"""Stage code and jobs to the PVC and run render shards as a Nautilus Indexed Job.

Layout on the PVC (``/outputs/blender-train-1m``)::

    bundle/<sha>/src.tar.gz            frozen ``src/`` tree (designs + vendored eval code)
    runs/<run>/jobs/<NNNNN>.jsonl      one shard of render jobs (task records inline)
    runs/<run>/clips/<family>_<id>/    video.mp4, manifest.json, masks/, key frames
    runs/<run>/shards/<NNNNN>.done     written last; a shard with a marker is skipped

Policy (CLAUDE.md, owner rules): namespace ``svcl-self-improve``; generic GPUs of at most
48 GiB, never A100/H100; no priority class; no tolerations; limits within 20 % of requests.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import logging
import subprocess
import tarfile
from pathlib import Path

logger = logging.getLogger(__name__)

NS = "svcl-self-improve"
POD = "think-gen-mon"
REMOTE = "/outputs/blender-train-1m"
BLENDER_TAR = "/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz"
ASSETS_TAR = "/outputs/design-previews-v2-20260917/source/design-assets.tar.gz"
ASSETS_SHA = "edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa"
GPU_PRODUCTS = [
    "NVIDIA-GeForce-RTX-4090",
    "NVIDIA-GeForce-RTX-3090",
    "NVIDIA-RTX-A6000",
    "NVIDIA-L40S",
    "NVIDIA-L40",
    "NVIDIA-A40",
    "NVIDIA-RTX-A5000",
    "NVIDIA-RTX-5000-Ada-Generation",
    "NVIDIA-A10",
    "NVIDIA-L4",
    "NVIDIA-GeForce-RTX-2080-Ti",
    "NVIDIA-RTX-A4000",
    "NVIDIA-RTX-4000-Ada-Generation",
    "Quadro-RTX-6000",
    "Quadro-RTX-8000",
    "NVIDIA-TITAN-RTX",
    "Tesla-V100-SXM2-32GB",
    "Tesla-V100-SXM2-16GB",
    "Tesla-T4",
    "Tesla-V100-PCIE-16GB",
]
BAD_HOSTS = [
    "uicnrp-fiona2.evl.uic.edu",
    "nautilus-ext-gpu01.fullerton.edu",
    "gpu-18.nrp.mghpcc.org",
    "hcc-nrp-shor-c6017.unl.edu",  # CUDA illegal-address faults in g46/g11 probes, 2026-11-23
    "ry-gpu-08.sdsc.optiputer.net",  # OPTIX_ERROR_LAUNCH_FAILURE in bulk2, 2026-11-24
    "hcc-chase-shor-c4715.unl.edu",  # OPTIX_ERROR_UNKNOWN in bulk2, 2026-11-24
    "k8s-haosu-20.sdsc.optiputer.net",  # "GPU is lost" admission errors (o66-probe2), 2026-11-23
    "k8s-chase-ci-07.calit2.optiputer.net",  # "CUDA cuInit: Driver not initialized", 2026-11-26
]


def kubectl(*args: str, data: bytes | None = None) -> str:
    """Run kubectl in the project namespace and return stdout."""
    r = subprocess.run(["kubectl", "-n", NS, *args], input=data, capture_output=True, check=False)
    if r.returncode:
        raise RuntimeError(f"kubectl {' '.join(args[:3])} failed: {r.stderr.decode()[-2000:]}")
    return r.stdout.decode()


def pvc_write(path: str, data: bytes) -> None:
    """Write bytes to a PVC path through the monitor pod."""
    script = f"mkdir -p $(dirname {path}) && cat > {path}.tmp && mv {path}.tmp {path}"
    kubectl("exec", "-i", POD, "--", "sh", "-c", script, data=data)


def source_bundle(root: Path) -> tuple[bytes, str]:
    """A reproducible tar.gz of ``src/think_gen`` (no caches); returns (bytes, sha256)."""
    buf = io.BytesIO()
    files = sorted(
        p
        for p in (root / "src" / "think_gen").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    )
    with (
        gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w") as t,
    ):
        for p in files:
            info = t.gettarinfo(str(p), arcname=str(p.relative_to(root)))
            info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
            with p.open("rb") as fh:
                t.addfile(info, fh)
    data = buf.getvalue()
    return data, hashlib.sha256(data).hexdigest()


def stage_bundle(root: Path) -> str:
    """Upload the source bundle if not already on the PVC; return its sha256."""
    data, sha = source_bundle(root)
    dest = f"{REMOTE}/bundle/{sha}/src.tar.gz"
    exists = kubectl("exec", POD, "--", "sh", "-c", f"test -f {dest} && echo yes || true").strip()
    if exists != "yes":
        pvc_write(dest, data)
    logger.info("bundle %s (%d bytes)", sha, len(data))
    return sha


def stage_jobs(run: str, shards: list[list[dict]]) -> None:
    """Upload shard job files for ``run``."""
    for i, jobs in enumerate(shards):
        body = "\n".join(json.dumps(j, separators=(",", ":")) for j in jobs) + "\n"
        pvc_write(f"{REMOTE}/runs/{run}/jobs/{i:05d}.jsonl", body.encode())


# Files `apt-get install ffmpeg <X/GL libs>` adds to the base image, snapshotted once by
# k8s/blender-train/job-runtime-libs.yaml (apt took 6+ min per pod on some nodes).
LIBS_TAR = "/outputs/blender-train-1m/tools/runtime-libs.tar.gz"
LIBS_SHA = "f3743ba598e08bf82cbabf8120aad6119ef91def0e0b2258a869f73bcab4f9c6"
POD_SCRIPT = """set -euo pipefail
export DEBIAN_FRONTEND=noninteractive OMP_NUM_THREADS=1
W=/tmp/bt; mkdir -p $W/blender $W/src $W/assets $W/out
echo "$BUNDLE_SHA  $REMOTE/bundle/$BUNDLE_SHA/src.tar.gz" | sha256sum -c - >/dev/null
tar -xzf $REMOTE/bundle/$BUNDLE_SHA/src.tar.gz -C $W/src
python3 $W/src/src/think_gen/blender_train/pod_worker.py --check-gpu
echo "$LIBS_SHA  $LIBS_TAR" | sha256sum -c - >/dev/null
tar -xzf $LIBS_TAR -C / && ldconfig
/usr/bin/ffmpeg -hide_banner -version >/dev/null  # fail fast if the libs snapshot is incomplete
tar -xJf $BLENDER_TAR -C $W/blender --strip-components=1
echo "$ASSETS_SHA  $ASSETS_TAR" | sha256sum -c - >/dev/null
tar -xzf $ASSETS_TAR -C $W/assets
python3 -u $W/src/src/think_gen/blender_train/pod_worker.py
"""


def job_manifest(
    run: str,
    bundle_sha: str,
    parallel: int,
    shards: int,
    size: int = 512,
    spp: int = 32,
    probe: bool = False,
    cpu: str = "2",
    memory: str = "8Gi",
    blender_threads: int = 2,
    deadline_s: int = 6 * 3600,
) -> dict:
    """Indexed Job rendering ``shards`` shard files with ``parallel`` pods."""
    name = f"bt-{run}"[:63]
    env = {
        "RUN_NAME": run,
        "REMOTE": REMOTE,
        "BUNDLE_SHA": bundle_sha,
        "BLENDER_TAR": BLENDER_TAR,
        "ASSETS_TAR": ASSETS_TAR,
        "ASSETS_SHA": ASSETS_SHA,
        "LIBS_TAR": LIBS_TAR,
        "LIBS_SHA": LIBS_SHA,
        "SIZE": str(size),
        "SPP": str(spp),
        "PROBE": "1" if probe else "0",
        "SHARD_STRIDE": str(parallel),
        "BLENDER_THREADS": str(blender_threads),
        "NVIDIA_DRIVER_CAPABILITIES": "compute,utility,graphics",
    }
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": name, "namespace": NS, "labels": {"app": "blender-train", "run": run}},
        "spec": {
            "completionMode": "Indexed",
            "completions": min(parallel, shards),
            "parallelism": min(parallel, shards),
            "backoffLimit": 2,
            "activeDeadlineSeconds": deadline_s,
            "ttlSecondsAfterFinished": 3 * 24 * 3600,
            "template": {
                "metadata": {"labels": {"app": "blender-train", "run": run}},
                "spec": {
                    "restartPolicy": "Never",
                    "affinity": {
                        "nodeAffinity": {
                            "requiredDuringSchedulingIgnoredDuringExecution": {
                                "nodeSelectorTerms": [
                                    {
                                        "matchExpressions": [
                                            {
                                                "key": "nvidia.com/gpu.product",
                                                "operator": "In",
                                                "values": GPU_PRODUCTS,
                                            },
                                            {
                                                "key": "nvidia.com/gpu.memory",
                                                "operator": "Lt",
                                                "values": ["49153"],
                                            },
                                            {
                                                "key": "kubernetes.io/hostname",
                                                "operator": "NotIn",
                                                "values": BAD_HOSTS,
                                            },
                                        ]
                                    }
                                ]
                            }
                        }
                    },
                    "containers": [
                        {
                            "name": "render",
                            "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                            "command": ["bash", "-lc", POD_SCRIPT],
                            "env": [{"name": k, "value": v} for k, v in env.items()],
                            "resources": {
                                "requests": {
                                    "cpu": cpu,
                                    "memory": memory,
                                    "nvidia.com/gpu": "1",
                                    "ephemeral-storage": "20Gi",
                                },
                                "limits": {
                                    "cpu": cpu,
                                    "memory": memory,
                                    "nvidia.com/gpu": "1",
                                    "ephemeral-storage": "24Gi",
                                },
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
            },
        },
    }


WHEELS_DIR = "/outputs/blender-train-1m/tools/wheels"
BULK_POD_SCRIPT = """set -euo pipefail
export POD_T0=$(date +%s)  # the worker counts start-up as GPU-idle time in its podstats
export DEBIAN_FRONTEND=noninteractive OMP_NUM_THREADS=1 OPENCV_NUM_THREADS=1
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1  # node core counts far exceed the pod's quota
W=/tmp/bt; mkdir -p $W/blender $W/src $W/assets $W/pylib
echo "$BUNDLE_SHA  $REMOTE/bundle/$BUNDLE_SHA/src.tar.gz" | sha256sum -c - >/dev/null
tar -xzf $REMOTE/bundle/$BUNDLE_SHA/src.tar.gz -C $W/src
python3 $W/src/src/think_gen/blender_train/pod_worker.py --check-gpu
echo "$LIBS_SHA  $LIBS_TAR" | sha256sum -c - >/dev/null
tar -xzf $LIBS_TAR -C / && ldconfig
/usr/bin/ffmpeg -hide_banner -version >/dev/null
python3 -m pip install -q --no-index --find-links $WHEELS_DIR --target $W/pylib \\
    opencv-python-headless pillow numpy
PYTHONPATH=$W/pylib python3 -c "import cv2, numpy, PIL"
tar -xJf $BLENDER_TAR -C $W/blender --strip-components=1
echo "$ASSETS_SHA  $ASSETS_TAR" | sha256sum -c - >/dev/null
tar -xzf $ASSETS_TAR -C $W/assets
python3 -u $W/src/src/think_gen/blender_train/bulk_worker.py
"""


def bulk_manifest(
    run: str,
    bundle_sha: str,
    pods: int,
    lanes: int = 5,
    size: int = 512,
    spp: int = 32,
    cpu: str = "8",
    memory: str = "12Gi",
    # Measured in bulk2 at 3 lanes (2026-11-24): 0.7-1.6 cores and 0.5-1.4 GiB per lane, GPU
    # memory 1-5 GB per pod; finished shards read a median 66 % GPU but 13 of 38 pods were under
    # 40 % (6 at 0 %, hung) and Nautilus throttled the account. One lane keeps a GPU ~25 % busy
    # (~11 % on the fastest-rendering families), so 5 lanes start a pod near 75 % and the
    # governor adds lanes up to ``max_lanes``; requests cover ``max_lanes`` and equal limits.
    max_lanes: int = 8,
    blender_threads: int = 2,
    deadline_s: int = 10 * 24 * 3600,
    ephemeral: str = "56Gi",
    design_bundle: str = "",
    fill_run: str = "",
    fill_lanes: int = 0,
) -> dict:
    """Bulk Job: ``pods`` pods, each running ``lanes`` shard lanes (the governor may add up to
    ``max_lanes``) that claim shards dynamically (``bulk_worker.py``); a pod exits when no
    claimable shard is left or it cannot keep its GPU above the Nautilus bar."""
    m = job_manifest(run, bundle_sha, pods, pods, size, spp, False, cpu, memory,
                     blender_threads, deadline_s)  # fmt: skip
    m["spec"]["backoffLimit"] = 1000  # preemptions and node faults; shards are claim-safe
    m["spec"]["ttlSecondsAfterFinished"] = 7 * 24 * 3600
    c = m["spec"]["template"]["spec"]["containers"][0]
    c["command"] = ["bash", "-lc", BULK_POD_SCRIPT]
    c["env"] = [e for e in c["env"] if e["name"] not in ("PROBE", "SHARD_STRIDE")]
    c["env"] += [
        {"name": "LANES", "value": str(lanes)},
        {"name": "MAX_LANES", "value": str(max(lanes, max_lanes))},
        {"name": "REQ_CPU", "value": str(_cores(cpu))},
        {"name": "REQ_MEM_GIB", "value": str(_gib(memory))},
        {"name": "WHEELS_DIR", "value": WHEELS_DIR},
        {"name": "STALE_S", "value": "2700"},
        {"name": "VERIFY_WORKERS", "value": "2"},
        {"name": "DESIGN_BUNDLE", "value": design_bundle or bundle_sha},
        {"name": "FILL_RUN", "value": fill_run},
        {"name": "FILL_LANES", "value": str(fill_lanes if fill_run else 0)},
        {"name": "NODE_NAME", "valueFrom": {"fieldRef": {"fieldPath": "spec.nodeName"}}},
    ]
    # Requests equal limits (Nautilus: limits within 20 % of requests).
    c["resources"]["requests"]["ephemeral-storage"] = ephemeral
    c["resources"]["limits"]["ephemeral-storage"] = ephemeral
    # 8 lanes need ~12 GB of GPU memory: keep to >= 24 GB cards (drops 2080 Ti, A4000, 4000 Ada).
    terms = m["spec"]["template"]["spec"]["affinity"]["nodeAffinity"][
        "requiredDuringSchedulingIgnoredDuringExecution"
    ]["nodeSelectorTerms"]
    for t in terms:
        t["matchExpressions"].append(
            {"key": "nvidia.com/gpu.memory", "operator": "Gt", "values": ["22000"]}
        )
    return m


def _cores(q: str) -> float:
    """Kubernetes CPU quantity -> cores (``"8"``, ``"500m"``)."""
    return float(q[:-1]) / 1000 if q.endswith("m") else float(q)


def _gib(q: str) -> float:
    """Kubernetes memory quantity -> GiB (``"12Gi"``, ``"512Mi"``)."""
    for suf, f in (("Gi", 1.0), ("Mi", 1 / 1024), ("G", 1e9 / 2**30), ("M", 1e6 / 2**30)):
        if q.endswith(suf):
            return round(float(q[: -len(suf)]) * f, 3)
    return round(float(q) / 2**30, 3)
