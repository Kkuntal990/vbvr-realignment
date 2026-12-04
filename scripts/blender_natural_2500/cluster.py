#!/usr/bin/env python3
"""Isolated Kubernetes staging and indexed rendering for the detailed 2,500-video campaign.

The source bundle is content-addressed, verified, and immutable. Every GPU worker prepares
Blender, Python, source and texture assets once on node-local disk, then processes its shard
through worker.py. Only the worker publishes completed artifacts and accepted markers.

Examples (manifest creation is the default; --apply explicitly launches infrastructure)::

    python scripts/blender_natural_2500/cluster.py create-stage --apply
    python scripts/blender_natural_2500/cluster.py stage
    python scripts/blender_natural_2500/cluster.py submit --phase probe --bundle-id SHA256
    python scripts/blender_natural_2500/cluster.py status

This utility never changes the existing bench500 states, benchmark, or older campaigns.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = "/outputs/blender-natural-2500-20260917"
NAMESPACE = "svcl-self-improve"
CONTEXT = "nautilus"
STAGE_POD = "bn2500-stage-20260917"
PVC = "think-gen-outputs-pvc"
MAX_PARALLELISM = 24
BLENDER_TAR = "/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz"
ASSET_TAR = "/outputs/design-previews-v2-20260917/source/design-assets.tar.gz"
ASSET_SHA256 = "edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa"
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
]
BAD_HOSTS = [
    "uicnrp-fiona2.evl.uic.edu",
    "nautilus-ext-gpu01.fullerton.edu",
    "gpu-18.nrp.mghpcc.org",
]


def campaign_root(value: str) -> str:
    """Permit only an isolated campaign directory directly below /outputs."""
    path = PurePosixPath(value)
    if str(path) != value or not re.fullmatch(
        r"/outputs/blender-natural-2500-[a-zA-Z0-9_-]+", value
    ):
        raise ValueError(f"Unsafe campaign root: {value!r}")
    return value


def digest(value: str) -> str:
    """Validate the immutable source/asset archive SHA-256 identifier."""
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Expected a lowercase 64-character SHA-256 digest")
    return value


def sha256(path: Path) -> str:
    """Hash an artifact with bounded memory."""
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def kubectl(*args: str, context: str = CONTEXT) -> list[str]:
    """Namespace every command, including read-only inspection."""
    return ["kubectl", "--context", context, "-n", NAMESPACE, *args]


def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
    """Run a subprocess, preserving explicit failure instead of falling back."""
    return subprocess.run(args, check=True, **kwargs)


def stage_manifest(name: str = STAGE_POD) -> dict[str, Any]:
    """A CPU-only PVC access helper; no privileged mode or GPU allocation."""
    return {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "name": name,
            "namespace": NAMESPACE,
            "labels": {"app": "blender-natural-2500", "bn2500-role": "stage"},
        },
        "spec": {
            "restartPolicy": "Never",
            "activeDeadlineSeconds": 172800,
            "containers": [
                {
                    "name": "stage",
                    "image": "python:3.11-slim-bookworm",
                    "command": ["python3", "-u", "-c", "import time; time.sleep(172800)"],
                    "resources": {
                        "requests": {"cpu": "1", "memory": "2Gi"},
                        "limits": {"cpu": "1", "memory": "2Gi"},
                    },
                    "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                }
            ],
            "volumes": [{"name": "outputs", "persistentVolumeClaim": {"claimName": PVC}}],
        },
    }


# This script is embedded in the Job, so it never executes mutable shared source.
RUNTIME = r"""set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
echo "BN2500_RUNTIME_START $(date -u +%FT%TZ) phase=$BN2500_PHASE" \
  "shard=$JOB_COMPLETION_INDEX/$BN2500_SHARDS"
nvidia-smi -L
python - <<'GPU_CHECK'
import ctypes, subprocess
rows = subprocess.check_output([
    'nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader,nounits'
], text=True).strip().splitlines()
if not rows:
    raise RuntimeError('No GPU assigned')
for row in rows:
    name, memory = row.rsplit(',', 1)
    if 'A100' in name.upper() or float(memory.strip()) > 49152:
        raise RuntimeError('GPU violates user policy: ' + row)
cuda = ctypes.CDLL('libcuda.so.1')
code = cuda.cuInit(0)
if code:
    raise RuntimeError('CUDA startup check failed: ' + str(code))
print('GPU_POLICY_AND_DRIVER_READY', flush=True)
GPU_CHECK
RUNTIME_ROOT=/tmp/bn2500
mkdir -p "$RUNTIME_ROOT" "$RUNTIME_ROOT/source" "$RUNTIME_ROOT/blender" "$BN2500_SCRATCH"
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 \
  libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 >"$RUNTIME_ROOT/apt.log"
python -m venv "$RUNTIME_ROOT/venv"
PYTHON="$RUNTIME_ROOT/venv/bin/python"
"$PYTHON" -m pip install --disable-pip-version-check -q \
  numpy==1.26.4 opencv-python-headless==4.10.0.84 Pillow==11.0.0 PyYAML==6.0.2 scipy==1.14.1
"$PYTHON" - <<'PY'
import hashlib, json, os, pathlib, shutil, tarfile
root = pathlib.Path('/tmp/bn2500')
source = pathlib.Path(os.environ['BN2500_BUNDLE'])
expected = os.environ['BN2500_BUNDLE_SHA256']
manifest = json.loads((source.parent / 'manifest.json').read_text())
if manifest['archive_sha256'] != expected:
    raise RuntimeError('Source manifest digest differs from pinned Job digest')
def copy_verified(source, destination, expected_hash):
    hash = hashlib.sha256()
    with open(source, 'rb') as inp, open(destination, 'wb') as out:
        for chunk in iter(lambda: inp.read(8 * 1024 * 1024), b''):
            hash.update(chunk); out.write(chunk)
    if hash.hexdigest() != expected_hash:
        raise RuntimeError('Archive SHA256 mismatch: ' + str(source))
def unpack(archive, destination):
    destination = pathlib.Path(destination)
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        for member in members:
            name = pathlib.PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isdir() or member.isfile()):
                raise RuntimeError('Unsafe archive entry: ' + member.name)
        tar.extractall(destination, members=members)
copy_verified(source, root / 'bundle.tar.gz', expected)
unpack(root / 'bundle.tar.gz', root / 'source')
if not (root / 'source/scripts/blender_natural_2500/worker.py').is_file():
    raise RuntimeError('Frozen source has no campaign worker.py')
blender_src = pathlib.Path(os.environ['BN2500_BLENDER_TAR'])
sidecar = blender_src.with_name(blender_src.name + '.sha256')
if not sidecar.is_file():
    raise RuntimeError('Missing staged Blender SHA256 sidecar: ' + str(sidecar))
blender_sha = sidecar.read_text().split()[0]
copy_verified(blender_src, root / 'blender.tar.xz', blender_sha)
asset_src = pathlib.Path(os.environ['BN2500_ASSET_TAR'])
copy_verified(asset_src, root / 'assets.tar.gz', os.environ['BN2500_ASSET_SHA256'])
unpack(root / 'assets.tar.gz', root / 'assets')
print('BN2500_ARCHIVES_VERIFIED', expected, flush=True)
PY
tar -xJf "$RUNTIME_ROOT/blender.tar.xz" -C "$RUNTIME_ROOT/blender" --strip-components=1
export BLENDER_BIN="$RUNTIME_ROOT/blender/blender"
export BN2500_ASSETS_ROOT="$RUNTIME_ROOT/assets"
export BN2500_BUNDLE_ROOT="$RUNTIME_ROOT/source"
export FFMPEG_BIN=/usr/bin/ffmpeg
export FFPROBE_BIN=/usr/bin/ffprobe
export PATH="$RUNTIME_ROOT/venv/bin:/usr/bin:$PATH"
"$BLENDER_BIN" --version
echo "BN2500_RUNTIME_READY $(date -u +%FT%TZ)"
args=(--campaign-root "$BN2500_ROOT" --bundle-root "$BN2500_BUNDLE_ROOT" \
      --shard-index "$JOB_COMPLETION_INDEX" --shards "$BN2500_SHARDS" --phase "$BN2500_PHASE")
if [[ -n "${BN2500_LIMIT:-}" ]]; then args+=(--limit "$BN2500_LIMIT"); fi
exec "$PYTHON" -u "$BN2500_BUNDLE_ROOT/scripts/blender_natural_2500/worker.py" "${args[@]}"
"""


def job_manifest(
    bundle_id: str,
    phase: str,
    *,
    root: str = DEFAULT_ROOT,
    parallelism: int = 1,
    shards: int = 1,
    limit: int | None = None,
    name: str | None = None,
    asset_archive: str = ASSET_TAR,
    asset_sha256: str = ASSET_SHA256,
) -> dict[str, Any]:
    """Build a policy-bounded indexed job; no calls to Kubernetes."""
    campaign_root(root)
    digest(bundle_id)
    digest(asset_sha256)
    if phase not in {"probe", "full"}:
        raise ValueError("phase must be probe or full")
    if not 1 <= parallelism <= MAX_PARALLELISM:
        raise ValueError(f"parallelism must be between 1 and {MAX_PARALLELISM}")
    if not parallelism <= shards <= (500 if phase == "probe" else 2500):
        raise ValueError("shards must cover parallelism and not exceed phase work-unit count")
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    job_name = name or f"bn2500-{phase}-{bundle_id[:10]}"
    if (
        not re.fullmatch(r"bn2500-[a-z0-9-]+", job_name)
        or len(job_name) + len(str(shards - 1)) > 57
    ):
        raise ValueError("Job name must begin bn2500- and leave room for indexed Pod suffixes")
    environment = {
        "BN2500_ROOT": root,
        "BN2500_BUNDLE": f"{root}/source/{bundle_id}/bundle.tar.gz",
        "BN2500_BUNDLE_SHA256": bundle_id,
        "BN2500_BLENDER_TAR": BLENDER_TAR,
        "BN2500_ASSET_TAR": asset_archive,
        "BN2500_ASSET_SHA256": asset_sha256,
        "BN2500_BENCH_ROOT": "/outputs/vbvr-bench",
        "BN2500_STATE_ROOT": "/outputs/bench500-blender/state",
        "BN2500_SCRATCH": "/tmp/bn2500/work",
        "BN2500_PHASE": phase,
        "BN2500_SHARDS": str(shards),
        "BN2500_EXPECTED_DESIGNS": "500",
        "BN2500_EXPECTED_UNITS": "2500",
        "PYTHONUNBUFFERED": "1",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NVIDIA_DRIVER_CAPABILITIES": "compute,utility,graphics",
    }
    if limit is not None:
        environment["BN2500_LIMIT"] = str(limit)
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": job_name,
            "namespace": NAMESPACE,
            "labels": {
                "app": "blender-natural-2500",
                "bn2500-role": "render",
                "bn2500-phase": phase,
                "bn2500-bundle": bundle_id[:12],
            },
        },
        "spec": {
            "completions": shards,
            "parallelism": parallelism,
            "completionMode": "Indexed",
            "backoffLimitPerIndex": 2,
            "maxFailedIndexes": min(8, shards),
            "activeDeadlineSeconds": 172800,
            "ttlSecondsAfterFinished": 172800,
            "template": {
                "metadata": {
                    "labels": {
                        "app": "blender-natural-2500",
                        "bn2500-role": "render",
                        "bn2500-phase": phase,
                    }
                },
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
                                ],
                            }
                        }
                    },
                    "containers": [
                        {
                            "name": "render",
                            "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                            "command": ["bash", "-lc", RUNTIME],
                            "env": [{"name": k, "value": v} for k, v in environment.items()]
                            + [
                                {
                                    "name": "POD_NAME",
                                    "valueFrom": {"fieldRef": {"fieldPath": "metadata.name"}},
                                },
                                {
                                    "name": "POD_UID",
                                    "valueFrom": {"fieldRef": {"fieldPath": "metadata.uid"}},
                                },
                                {
                                    "name": "JOB_COMPLETION_INDEX",
                                    "valueFrom": {
                                        "fieldRef": {
                                            "fieldPath": (
                                                "metadata.annotations["
                                                "'batch.kubernetes.io/job-completion-index']"
                                            ),
                                        }
                                    },
                                },
                            ],
                            "resources": {
                                "requests": {
                                    "cpu": "500m",
                                    "memory": "12Gi",
                                    "nvidia.com/gpu": "1",
                                    "ephemeral-storage": "24Gi",
                                },
                                "limits": {
                                    "cpu": "500m",
                                    "memory": "12Gi",
                                    "nvidia.com/gpu": "1",
                                    "ephemeral-storage": "24Gi",
                                },
                            },
                            "volumeMounts": [
                                {"name": "outputs", "mountPath": "/outputs"},
                                {"name": "shm", "mountPath": "/dev/shm"},
                            ],
                        }
                    ],
                    "volumes": [
                        {"name": "outputs", "persistentVolumeClaim": {"claimName": PVC}},
                        {"name": "shm", "emptyDir": {"medium": "Memory", "sizeLimit": "2Gi"}},
                    ],
                },
            },
        },
    }


def default_sources(repo: Path, sibling: Path) -> list[tuple[Path, str]]:
    """Ordered source overlays, excluding unrelated code and large output trees."""
    required = [
        (sibling / "scripts/bench500", "scripts/bench500"),
        (sibling / "configs/bench500", "configs/bench500"),
        (sibling / "scripts/themes", "scripts/themes"),
        (repo / "scripts/themes", "scripts/themes"),
        (repo / "scripts/design_previews", "scripts/design_previews"),
        (repo / "scripts/blender_natural_2500", "scripts/blender_natural_2500"),
        (repo / "configs/blender_natural_2500", "configs/blender_natural_2500"),
        (
            repo / "outputs/blender-natural-2500-20260917/planning/family-inventory.json",
            "configs/blender_natural_2500/inventory.json",
        ),
        (repo / "k8s/blender-natural-2500", "k8s/blender-natural-2500"),
    ]
    optional = [
        (repo / "docs/design-preview-v2-ideas.md", "docs/design-preview-v2-ideas.md"),
        (repo / "docs/blender-natural-2500-designs.md", "docs/blender-natural-2500-designs.md"),
    ]
    for path, _ in required:
        if not path.exists():
            raise FileNotFoundError(f"Missing campaign bundle input: {path}")
    return required + [(p, target) for p, target in optional if p.exists()]


def bundle_files(sources: list[tuple[Path, str]]) -> dict[str, Path]:
    """Expand explicit inputs with deterministic archive names and no symlink traversal."""
    files: dict[str, Path] = {}
    excluded = {".git", ".venv", "__pycache__", "node_modules", "assets-local", ".DS_Store"}
    for source, target in sources:
        destination = PurePosixPath(target)
        if destination.is_absolute() or ".." in destination.parts:
            raise ValueError(f"Unsafe bundle target: {target}")
        if source.is_symlink() or not source.exists():
            raise ValueError(f"Bundle input must exist and not be a symlink: {source}")
        entries = sorted(source.rglob("*")) if source.is_dir() else [source]
        for entry in entries:
            if entry.is_symlink():
                raise ValueError(f"Symlink in bundle input: {entry}")
            if not entry.is_file():
                continue
            relative = entry.relative_to(source) if source.is_dir() else Path()
            if any(part in excluded or ".bak-" in part for part in relative.parts):
                continue
            if entry.suffix in {".pyc", ".pyo", ".mp4", ".blend", ".zip", ".tar", ".gz"}:
                continue
            name = str(destination / relative) if source.is_dir() else str(destination)
            files[name] = entry
    if "scripts/blender_natural_2500/worker.py" not in files:
        raise ValueError("Cannot stage a runnable bundle without campaign worker.py")
    return files


def make_bundle(files: dict[str, Path], archive: Path) -> dict[str, Any]:
    """Write byte-reproducible tar.gz with normalized ownership/time metadata."""
    manifest_files = []
    with (
        archive.open("wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as compressed,
    ):
        with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as tar:
            for name, path in sorted(files.items()):
                content = path.read_bytes()
                info = tarfile.TarInfo(name)
                info.size = len(content)
                info.mode = 0o755 if path.suffix == ".sh" else 0o644
                tar.addfile(info, io.BytesIO(content))
                manifest_files.append(
                    {
                        "path": name,
                        "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(),
                    }
                )
    return {
        "schema": "blender-natural-2500-source/v1",
        "archive_sha256": sha256(archive),
        "archive_bytes": archive.stat().st_size,
        "files": manifest_files,
    }


REMOTE_STAGE = r"""
import hashlib, json, os, pathlib, shutil, sys, tarfile, uuid
root, bundle_id, manifest_text = sys.argv[1:]
manifest = json.loads(manifest_text)
parent = pathlib.Path(root) / 'source'; parent.mkdir(parents=True, exist_ok=True)
dest = parent / bundle_id
temporary = parent / ('.upload-' + uuid.uuid4().hex)
temporary.mkdir()
try:
    archive = temporary / 'bundle.tar.gz'
    hash = hashlib.sha256(); count = 0
    with archive.open('wb') as out:
        for chunk in iter(lambda: sys.stdin.buffer.read(1024 * 1024), b''):
            out.write(chunk); hash.update(chunk); count += len(chunk)
    if hash.hexdigest() != bundle_id or count != manifest['archive_bytes']:
        raise RuntimeError('Uploaded archive byte count or SHA256 differs from manifest')
    with tarfile.open(archive) as tar:
        names = tar.getnames()
        if names != [entry['path'] for entry in manifest['files']]:
            raise RuntimeError('Archive inventory differs from source manifest')
    (temporary / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    if dest.exists():
        old = json.loads((dest / 'manifest.json').read_text())
        if old != manifest:
            raise RuntimeError('Immutable source exists with different metadata')
        existing = hashlib.sha256()
        with (dest / 'bundle.tar.gz').open('rb') as inp:
            for chunk in iter(lambda: inp.read(1024 * 1024), b''): existing.update(chunk)
        if existing.hexdigest() != bundle_id:
            raise RuntimeError('Previously staged immutable bundle is corrupt')
        shutil.rmtree(temporary)
    else:
        temporary.rename(dest)
    print(json.dumps({'status': 'staged', 'source': str(dest), 'sha256': bundle_id,
                      'bytes': count, 'files': len(manifest['files'])}))
finally:
    if temporary.exists(): shutil.rmtree(temporary)
"""


def write_manifest(doc: dict[str, Any], path: Path) -> None:
    """JSON is a YAML subset accepted directly by kubectl, without local dependencies."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"Manifest: {path}")


def apply_manifest(path: Path, context: str, apply: bool) -> None:
    """Validate locally and optionally submit a concrete manifest."""
    run(kubectl("apply", "--dry-run=client", "-f", str(path), context=context))
    if apply:
        run(kubectl("apply", "-f", str(path), context=context))


def parse_args() -> argparse.Namespace:
    """Read one isolated campaign infrastructure command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", default=CONTEXT)
    parser.add_argument("--campaign-root", default=DEFAULT_ROOT)
    parser.add_argument("--pod", default=STAGE_POD)
    subs = parser.add_subparsers(dest="command", required=True)
    create = subs.add_parser("create-stage", help="Write/optionally create CPU PVC helper")
    create.add_argument("--apply", action="store_true")
    create.add_argument("--out", type=Path, default=REPO / "k8s/blender-natural-2500/stage.yaml")
    stage = subs.add_parser("stage", help="Build and atomically upload an immutable source bundle")
    stage.add_argument("--repo", type=Path, default=REPO)
    stage.add_argument("--sibling", type=Path, default=REPO.parent / "vbvr-bench500-blender")
    stage.add_argument("--include", action="append", default=[], metavar="SOURCE=ARCHIVE_PATH")
    stage.add_argument(
        "--out", type=Path, default=REPO / "outputs/blender-natural-2500-20260917/bundles"
    )
    stage.add_argument("--local-only", action="store_true")
    submit = subs.add_parser("submit", help="Write/optionally launch indexed GPU workers")
    submit.add_argument("--bundle-id", required=True)
    submit.add_argument("--phase", choices=["probe", "full"], required=True)
    submit.add_argument("--parallelism", type=int, default=1)
    submit.add_argument("--shards", type=int, default=1)
    submit.add_argument("--limit", type=int)
    submit.add_argument("--name")
    submit.add_argument("--asset-archive", default=ASSET_TAR)
    submit.add_argument("--asset-sha256", default=ASSET_SHA256)
    submit.add_argument("--out", type=Path)
    submit.add_argument("--apply", action="store_true")
    subs.add_parser("status", help="Inspect only this campaign's pods/jobs and completion markers")
    return parser.parse_args()


def main() -> None:
    """Execute CLI, surfacing staging/runtime errors as nonzero failures."""
    args = parse_args()
    root = campaign_root(args.campaign_root)
    if not re.fullmatch(r"bn2500-[a-z0-9-]+", args.pod):
        raise ValueError("CPU helper pod name must begin bn2500-")
    if args.command == "create-stage":
        write_manifest(stage_manifest(args.pod), args.out)
        apply_manifest(args.out, args.context, args.apply)
    elif args.command == "stage":
        sources = default_sources(args.repo, args.sibling)
        for item in args.include:
            src, sep, dst = item.partition("=")
            if not sep:
                raise ValueError("--include expects SOURCE=ARCHIVE_PATH")
            sources.append((Path(src).expanduser(), dst))
        files = bundle_files(sources)
        args.out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="bn2500-bundle-") as temporary:
            archive = Path(temporary) / "bundle.tar.gz"
            manifest = make_bundle(files, archive)
            bundle_id = manifest["archive_sha256"]
            local = args.out / bundle_id
            local.mkdir(exist_ok=True)
            saved = local / "bundle.tar.gz"
            if saved.exists() and sha256(saved) != bundle_id:
                raise RuntimeError(f"Corrupt local immutable bundle: {saved}")
            if not saved.exists():
                import shutil

                shutil.copy2(archive, saved)
            (local / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
            if not args.local_only:
                with archive.open("rb") as stream:
                    run(
                        kubectl(
                            "exec",
                            "-i",
                            args.pod,
                            "--",
                            "python3",
                            "-c",
                            REMOTE_STAGE,
                            root,
                            bundle_id,
                            json.dumps(manifest, separators=(",", ":")),
                            context=args.context,
                        ),
                        stdin=stream,
                    )
            print(
                json.dumps(
                    {
                        "bundle_id": bundle_id,
                        "local": str(local),
                        "source": f"{root}/source/{bundle_id}",
                        "files": len(files),
                    },
                    indent=2,
                )
            )
    elif args.command == "submit":
        doc = job_manifest(
            args.bundle_id,
            args.phase,
            root=root,
            parallelism=args.parallelism,
            shards=args.shards,
            limit=args.limit,
            name=args.name,
            asset_archive=args.asset_archive,
            asset_sha256=args.asset_sha256,
        )
        out = args.out or REPO / "k8s/blender-natural-2500" / f"{doc['metadata']['name']}.yaml"
        write_manifest(doc, out)
        if args.apply:
            check = (
                "import pathlib,sys; p=pathlib.Path(sys.argv[1]); "
                "assert (p/'bundle.tar.gz').is_file() and (p/'manifest.json').is_file(), p"
            )
            run(
                kubectl(
                    "exec",
                    args.pod,
                    "--",
                    "python3",
                    "-c",
                    check,
                    f"{root}/source/{args.bundle_id}",
                    context=args.context,
                )
            )
        apply_manifest(out, args.context, args.apply)
    else:
        run(
            kubectl(
                "get",
                "pods,jobs",
                "-l",
                "app=blender-natural-2500",
                "-o",
                "wide",
                context=args.context,
            )
        )
        inspect = (
            "import collections,json,pathlib,sys; p=pathlib.Path(sys.argv[1]); "
            "files=list(p.rglob('accepted.json'))+list(p.rglob('complete.json')); "
            "print(json.dumps({'root':str(p),'completion_markers':len(files),"
            "'source_bundles':len(list((p/'source').glob('*/manifest.json')))},indent=2))"
        )
        run(kubectl("exec", args.pod, "--", "python3", "-c", inspect, root, context=args.context))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, FileNotFoundError, subprocess.CalledProcessError) as error:
        print(f"cluster: {error}", file=sys.stderr)
        sys.exit(1)
