#!/usr/bin/env python3
"""Run pinned source revisions on the prepared namespace validation pod."""

from __future__ import annotations

import argparse
import subprocess

import cluster

POD = "bn2500-validation-20260917"
PREPARE = r"""
import hashlib,pathlib,sys,tarfile
sha=sys.argv[1];root=pathlib.Path('/tmp/bn2500')/('source-'+sha)
archive=pathlib.Path('/outputs/blender-natural-2500-20260917/source')/sha/'bundle.tar.gz'
raw=archive.read_bytes()
if hashlib.sha256(raw).hexdigest()!=sha: raise RuntimeError('source hash mismatch')
root.mkdir(exist_ok=True)
with tarfile.open(archive) as tar:
    for m in tar.getmembers():
        p=pathlib.PurePosixPath(m.name)
        if p.is_absolute() or '..' in p.parts or not(m.isfile() or m.isdir()):
            raise RuntimeError('Unsafe archive path')
    tar.extractall(root)
print(root,flush=True)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--pod", default=POD, help="Prepared GPU pod in svcl-self-improve")
    parser.add_argument("--units", required=True, help="F/00000/d comma-separated explicit units")
    parser.add_argument("--phase", choices=("probe", "full"), default="probe")
    args = parser.parse_args()
    sha = cluster.digest(args.bundle_id)
    subprocess.run(
        cluster.kubectl("exec", "-i", args.pod, "--", "python3", "-c", PREPARE, sha), check=True
    )
    root = f"/tmp/bn2500/source-{sha}"
    command = cluster.kubectl(
        "exec",
        args.pod,
        "--",
        "env",
        "BLENDER_BIN=/tmp/bn2500/blender/blender",
        "BN2500_ASSETS_ROOT=/tmp/bn2500/assets",
        "BN2500_SCRATCH=/tmp/bn2500/work",
        f"BN2500_SELECT_UNITS={args.units}",
        f"BN2500_BUNDLE_SHA256={sha}",
        "/tmp/bn2500/venv/bin/python",
        "-u",
        root + "/scripts/blender_natural_2500/worker.py",
        "--campaign-root",
        cluster.DEFAULT_ROOT,
        "--bundle-root",
        root,
        "--shard-index",
        "0",
        "--shards",
        "1",
        "--phase",
        args.phase,
    )
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
