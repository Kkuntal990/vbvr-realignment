#!/usr/bin/env bash
# A separate, credential-free viewing runtime. No generation controller is launched.
set -euo pipefail

GALLERY_BASE=/outputs/natural-omni/natural-omni-500x5-v1
GALLERY_WORKSPACE="$GALLERY_BASE/workspace"
GALLERY_RUNTIME=/opt/omni-gallery-runtime
: "${POD_UID:?Kubernetes Pod UID is required}"
: "${POD_NAME:?Kubernetes Pod name is required}"
GALLERY_LOGS="$GALLERY_BASE/cluster-logs/gallery-p2/$POD_UID"
mkdir -p "$GALLERY_RUNTIME" "$GALLERY_LOGS"
export PIP_CACHE_DIR="$GALLERY_RUNTIME/pip-cache"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ffmpeg ca-certificates > "$GALLERY_LOGS/apt.log"
python -m venv "$GALLERY_RUNTIME/venv"
"$GALLERY_RUNTIME/venv/bin/pip" install --disable-pip-version-check \
  Pillow==12.2.0 numpy==2.4.6 opencv-python-headless==5.0.0.93 aiohttp==3.14.1 \
  > "$GALLERY_LOGS/pip.log" 2>&1
cd "$GALLERY_WORKSPACE"
export PYTHONPATH="$GALLERY_WORKSPACE"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
exec "$GALLERY_RUNTIME/venv/bin/python" -u -m scripts.natural_omni.campaign_gallery \
  serve --root outputs/natural-omni-500x5-v1 --port 8783 --lifetime 691140 \
  --pod-uid "$POD_UID" --pod-name "$POD_NAME" --log-directory "$GALLERY_LOGS" \
  > >(tee -a "$GALLERY_LOGS/supervisor.log") 2>&1
