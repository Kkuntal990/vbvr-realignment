#!/usr/bin/env bash
set -euo pipefail

RUN_BASE=/outputs/natural-omni/natural-omni-500x5-v1
WORKSPACE="$RUN_BASE/workspace"
RUNTIME=/opt/omni-runtime
mkdir -p "$WORKSPACE" "$RUNTIME" "$RUN_BASE/cluster-logs"
export PIP_CACHE_DIR="$RUNTIME/pip-cache"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ffmpeg ca-certificates util-linux >/tmp/omni-apt.log

# Install the many small environment files on pod-local disk: creating a venv
# directly on CephFS was measured to block for minutes on metadata operations.
# Package cache is local too; all campaign artifacts remain persistent.
(
  flock -x 9
  if ! test -x "$RUNTIME/venv/bin/python"; then
    python -m venv "$RUNTIME/venv"
  fi
  sha256sum /opt/omni-bootstrap/requirements.txt | cut -d' ' -f1 > /tmp/omni-requirements.sha256
  if ! cmp -s /tmp/omni-requirements.sha256 "$RUNTIME/requirements.sha256"; then
    "$RUNTIME/venv/bin/pip" install --disable-pip-version-check \
      -r /opt/omni-bootstrap/requirements.txt > /tmp/omni-pip.log 2>&1
    cp /tmp/omni-requirements.sha256 "$RUNTIME/requirements.sha256"
  fi
) 9>"$RUNTIME/bootstrap.lock"

cd "$WORKSPACE"
mkdir -p "$RUNTIME/bin"
cp /opt/omni-bootstrap/ffmpeg-bounded.sh "$RUNTIME/bin/ffmpeg"
chmod 755 "$RUNTIME/bin/ffmpeg"
export PATH="$RUNTIME/bin:$PATH"
export PYTHONPATH="$WORKSPACE"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
if test "${1:-}" = stage; then
  "$RUNTIME/venv/bin/python" /opt/omni-bootstrap/diagnostic.py \
    | tee "$RUN_BASE/cluster-logs/diagnostic.json"
  touch "$RUN_BASE/cluster-logs/staging-ready"
  # Remain available for credential-free upload/download via kubectl exec.
  exec sleep 172000
elif test "${1:-}" = prepare; then
  "$RUNTIME/venv/bin/python" /opt/omni-bootstrap/diagnostic.py \
    | tee "$RUN_BASE/cluster-logs/prepare-diagnostic.json"
  test -s docs/natural-omni-500x5-domain-catalog-v1.json
  exec "$RUNTIME/venv/bin/python" -u -m scripts.natural_omni.campaign_data \
    prepare --workers 4 --root outputs/natural-omni-500x5-v1 \
    --domains docs/natural-omni-500x5-domain-catalog-v1.json \
    > >(tee -a "$RUN_BASE/cluster-logs/prepare.log") 2>&1
elif test "${1:-}" = run; then
  "$RUNTIME/venv/bin/python" /opt/omni-bootstrap/diagnostic.py \
    | tee "$RUN_BASE/cluster-logs/controller-diagnostic.json"
  test -s outputs/natural-omni-500x5-v1/manifest.json
  # Submission is explicit; no automatic generation follows the staging job.
  exec "$RUNTIME/venv/bin/python" -u -m scripts.natural_omni.campaign \
    run --workers 32 --root outputs/natural-omni-500x5-v1
else
  echo 'Expected stage, prepare or run' >&2
  exit 2
fi
