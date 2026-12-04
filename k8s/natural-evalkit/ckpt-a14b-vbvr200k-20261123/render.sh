#!/bin/bash
# usage: render.sh NAME SHARD SHARDS SMOKE(--smoke|"") DEADLINE_SECONDS GPU_PRODUCTS(comma list) [OUTDIR] [h100|a100]
# h100 adds priorityClassName: opportunistic and nvidia.com/h100 (CLAUDE.md: H100 only).
# a100 requests nvidia.com/a100 at priority 0 (no priorityClassName); pin GPU_PRODUCTS=NVIDIA-A100-SXM4-80GB.
set -euo pipefail
export NAME=$1 SHARD=$2 SHARDS=$3 SMOKE=$4 DEADLINE=$5 GPU_PRODUCTS=$6 OUTDIR=${7:-generation} GPU_RESOURCE=nvidia.com/gpu
# Optional env: SRCDIR (run-root source dir, default src), IDENTITY (model identity JSON), EXTRA (generate args).
export SRCDIR=${SRCDIR:-src} IDENTITY=${IDENTITY:-/outputs/natural-model-campaign-20261102/model-identity-wan.json} EXTRA=${EXTRA:-}
case "${8:-}" in h100) GPU_RESOURCE=nvidia.com/h100 ;; a100) GPU_RESOURCE=nvidia.com/a100 ;; "") ;; *) echo "unknown GPU class: $8" >&2; exit 1 ;; esac
if [ "$GPU_RESOURCE" = nvidia.com/a100 ] && [ "$GPU_PRODUCTS" != NVIDIA-A100-SXM4-80GB ]; then echo "a100 needs GPU_PRODUCTS=NVIDIA-A100-SXM4-80GB (SXM4 only)" >&2; exit 1; fi
out=$(envsubst '${NAME} ${SHARD} ${SHARDS} ${SMOKE} ${DEADLINE} ${GPU_PRODUCTS} ${OUTDIR} ${GPU_RESOURCE} ${SRCDIR} ${IDENTITY} ${EXTRA}' < "$(dirname "$0")/job-template.yaml")
if [ "${8:-}" = h100 ]; then out=$(sed 's/^      restartPolicy: Never/      restartPolicy: Never\n      priorityClassName: opportunistic/' <<< "$out"); fi
printf '%s\n' "$out"
