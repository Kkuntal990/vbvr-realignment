#!/usr/bin/env bash
# Reproducible native Cosmos environment; only media decoding uses a CPU wheel.
set -euo pipefail
TASK_ROOT=/outputs/natural-v2v-codex
FRAMEWORK=/workspace/cosmos-framework
REVISION=0fe093eafbac390ffb7906a6f4ed9f558fe42c4c
export GIT_LFS_SKIP_SMUDGE=1 UV_CACHE_DIR=/workspace/uv-cache UV_HTTP_TIMEOUT=600
apt-get update -qq
apt-get install -y -qq git git-lfs build-essential ffmpeg libgl1 libglib2.0-0 libx11-dev libxcb1
mkdir -p /workspace
git clone --depth 1 https://github.com/NVIDIA/cosmos-framework.git "$FRAMEWORK"
git -C "$FRAMEWORK" fetch --depth 1 origin "$REVISION"
git -C "$FRAMEWORK" checkout --detach "$REVISION"
cd "$FRAMEWORK"
uv sync --frozen --all-extras --group cu128-train --python /usr/local/bin/python3.13
# The upstream helper defaults to CPU decode. Preserve torch/CUDA and replace
# only the same-release decoder wheel, avoiding its unused CUDA NPP dependency.
uv pip install --python .venv/bin/python --no-deps --reinstall \
  'torchcodec==0.10.0' --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python "$TASK_ROOT/code/preflight_cosmos_transfer.py" \
  --root "$TASK_ROOT" --report "$TASK_ROOT/logs/preflight-${HOSTNAME}.json"
