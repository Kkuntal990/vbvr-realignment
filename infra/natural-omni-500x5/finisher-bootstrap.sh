#!/usr/bin/env bash
# Publication-only CPU runtime. This never launches the generation controller or loads its secret.
set -euo pipefail

FINISHER_BASE=/outputs/natural-omni/natural-omni-500x5-v1
FINISHER_WORKSPACE="$FINISHER_BASE/workspace"
FINISHER_RUNTIME=/opt/omni-finisher-runtime
mkdir -p "$FINISHER_RUNTIME" "$FINISHER_BASE/cluster-logs"
export PIP_CACHE_DIR="$FINISHER_RUNTIME/pip-cache"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ffmpeg ca-certificates > /tmp/omni-finisher-apt.log
python -m venv "$FINISHER_RUNTIME/venv"
"$FINISHER_RUNTIME/venv/bin/pip" install --disable-pip-version-check \
  Pillow==12.2.0 numpy==2.4.6 opencv-python-headless==5.0.0.93 \
  > /tmp/omni-finisher-pip.log 2>&1
cd "$FINISHER_WORKSPACE"
export PYTHONPATH="$FINISHER_WORKSPACE"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
exec "$FINISHER_RUNTIME/venv/bin/python" -u -m scripts.natural_omni.campaign_finisher \
  wait --root outputs/natural-omni-500x5-v1 --workers 4 --interval 120 --package-timeout 21600 \
  > >(tee -a "$FINISHER_BASE/cluster-logs/finisher.log") 2>&1
