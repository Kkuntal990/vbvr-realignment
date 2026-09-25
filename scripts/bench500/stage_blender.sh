#!/usr/bin/env bash
# Stage the official Blender Linux tarball ONCE on the PVC for the bench500 render/probe pods.
#
# Pods never copy the unpacked /outputs/tools/blender-* directory (5.6k small files: 394 s on
# CephFS in the 2026-09-14 smoke) and never download per pod. They untar this single file to
# local disk instead (k8s/bench500/job-b500-{render,probe,gpu-smoke}.yaml, B500_BLENDER_TAR).
#
# What it does, inside the helper pod (python3 only; the pod has no curl/wget):
#   1. fetch https://download.blender.org/release/Blender<MAJ.MIN>/blender-<V>.sha256
#   2. stream blender-<V>-linux-x64.tar.xz into <dest>/.<name>.partial, hashing on the way
#   3. compare against the published sha256; only then rename into place and write <name>.sha256
# An existing verified tarball is left alone unless --force.
#
# Usage:
#   scripts/bench500/stage_blender.sh [--version 4.3.2] [--pod think-gen-mon] [--force]
set -euo pipefail

NS=svcl-self-improve
POD=think-gen-mon
VERSION=4.3.2
DEST=/outputs/bench500-blender/tools
FORCE=0

die() { echo "stage_blender: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --version) [ $# -ge 2 ] || die "--version needs a value"; VERSION="$2"; shift 2 ;;
    --pod) [ $# -ge 2 ] || die "--pod needs a value"; POD="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) die "unknown argument $1" ;;
  esac
done
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "bad version $VERSION"

kubectl exec -i "$POD" -n "$NS" -- env B500_VERSION="$VERSION" B500_DEST="$DEST" \
  B500_FORCE="$FORCE" python3 - <<'PY'
import hashlib
import os
import sys
import time
import urllib.request

version, dest, force = os.environ["B500_VERSION"], os.environ["B500_DEST"], os.environ["B500_FORCE"]
series = ".".join(version.split(".")[:2])
base = f"https://download.blender.org/release/Blender{series}/"
name = f"blender-{version}-linux-x64.tar.xz"
final, sha_path = os.path.join(dest, name), os.path.join(dest, name + ".sha256")
headers = {"User-Agent": "bench500-blender-stage/1.0 (curl-compatible)"}  # the CDN 403s urllib's UA


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120)


os.makedirs(dest, exist_ok=True)
with fetch(base + f"blender-{version}.sha256") as r:
    table = r.read().decode()
expected = next((ln.split()[0] for ln in table.splitlines() if ln.strip().endswith(name)), None)
if not expected:
    sys.exit(f"{name} not listed in blender-{version}.sha256")
if os.path.isfile(final) and os.path.isfile(sha_path) and force != "1":
    if open(sha_path).read().split()[0] == expected:
        print(f"already staged: {final} sha256 {expected}")
        sys.exit(0)
partial = os.path.join(dest, f".{name}.partial")
t0, h, n = time.time(), hashlib.sha256(), 0
with fetch(base + name) as r, open(partial, "wb") as fh:
    while chunk := r.read(8 << 20):
        fh.write(chunk)
        h.update(chunk)
        n += len(chunk)
got = h.hexdigest()
if got != expected:
    os.unlink(partial)
    sys.exit(f"sha256 mismatch: got {got}, expected {expected}")
os.replace(partial, final)
with open(sha_path, "w") as fh:
    fh.write(f"{got}  {name}\n")
print(f"staged {final}: {n / 1e6:.1f} MB in {time.time() - t0:.1f}s, sha256 {got}")
PY
