#!/bin/bash
# usage: launch_full.sh SHARDS DEADLINE_SECONDS GPU_PRODUCT OUTDIR [STAGGER_SECONDS=600] [GPU_CLASS(h100|a100)]
# env: PREFIX (job name stem, default ckpt-a14b-full), SRCDIR / IDENTITY / EXTRA (passed to render.sh).
# Submits $PREFIX-<k>-20261123 for k=0..SHARDS-1, one at a time, STAGGER apart so the
# model loads (57 GB from cephfs each) do not all overlap. A submission denied by the Nautilus
# low-utilisation admission throttle is retried every 5 min (it is account-wide and clears on
# its own), as is a Kueue admission webhook outage; any other error stops the launcher. Existing jobs are skipped, so a re-run resumes.
# Launch detached: setsid nohup launch_full.sh ... > launch.log 2>&1 < /dev/null &
set -uo pipefail
D=$(cd "$(dirname "$0")" && pwd)
SHARDS=$1 DEADLINE=$2 PRODUCT=$3 OUTDIR=$4 STAGGER=${5:-600} GPU_CLASS=${6:-} PREFIX=${PREFIX:-ckpt-a14b-full}
mkdir -p "$D/rendered"
for k in $(seq 0 $((SHARDS - 1))); do
  NAME=$PREFIX-$k-20261123
  if kubectl get job -n svcl-self-improve "$NAME" >/dev/null 2>&1; then
    echo "$(date -u +%FT%T) exists $NAME"
    continue
  fi
  "$D/render.sh" "$NAME" "$k" "$SHARDS" "" "$DEADLINE" "$PRODUCT" "$OUTDIR" $GPU_CLASS > "$D/rendered/$NAME.yaml"
  for attempt in $(seq 1 288); do
    if out=$(kubectl apply -f "$D/rendered/$NAME.yaml" 2>&1); then
      echo "$(date -u +%FT%T) submitted $NAME: $out"
      break
    fi
    if ! grep -qE "utilization is too low|failed calling webhook" <<< "$out"; then
      echo "$(date -u +%FT%T) FATAL $NAME: $out"
      exit 1
    fi
    echo "$(date -u +%FT%T) refused $NAME (attempt $attempt): ${out:0:160}; retry in 300 s"
    sleep 300
  done
  kubectl get job -n svcl-self-improve "$NAME" >/dev/null 2>&1 || { echo "gave up on $NAME"; exit 1; }
  if [ "$k" -lt $((SHARDS - 1)) ]; then sleep "$STAGGER"; fi
done
echo "$(date -u +%FT%T) all $SHARDS shards submitted"
