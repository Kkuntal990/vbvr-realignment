#!/usr/bin/env bash
# Launch a sharded native-resolution VBVR-Bench evaluation for any checkpoint
# (base / full-FT / LoRA) and score it -> mean_score. Renders the k8s templates
# (job-vbvr-eval-gen.yaml + job-vbvr-eval-score.yaml) and applies them. The score
# Job's initContainer waits for all gen shards to finish, so one invocation runs
# the whole gen->score pipeline.
#
# Prereqs (one-time): /outputs/vbvr-bench (the 500-sample bench), /outputs/models/
# Wan2.2-TI2V-5B (HF-prefetched weights), and /outputs/think-gen-src (this repo,
# staged via `git archive HEAD | kubectl exec ... tar -x`).
#
# Usage:
#   scripts/eval/launch_vbvr_eval.sh --name <run> [--dit PATH | --lora PATH] [opts]
#   scripts/eval/launch_vbvr_eval.sh --name <run> --a14b --high-lora PATH --low-lora PATH [opts]
#
#   --name NAME         Run id; outputs -> /outputs/eval/<NAME>/, score ->
#                       /outputs/eval/<NAME>.results.log. Must be DNS-1123
#                       (lowercase a-z 0-9 '-'), <= 40 chars. REQUIRED.
#   --dit PATH          Full-FT DiT checkpoint (.safetensors on the PVC). Replaces
#                       the base DiT. Mutually exclusive with --lora. (TI2V-5B path.)
#   --lora PATH         LoRA adapter (.safetensors) fused onto the base DiT. (TI2V-5B.)
#   --a14b              Wan2.2-I2V-A14B dual-expert MoE path: use --high-lora/--low-lora
#                       (not --dit/--lora). Renders job-wan-a14b-eval-gen.yaml (128Gi/shard,
#                       bf16 offload) and defaults --model-dir to the A14B weights.
#   --high-lora PATH    A14B high-noise adapter (.safetensors) -> pipe.dit  (needs --a14b).
#   --low-lora PATH     A14B low-noise adapter (.safetensors) -> pipe.dit2 (needs --a14b).
#   --lora-alpha A      LoRA merge strength (default 1.0; applies to --lora/--high/--low).
#   --shards N          Number of 1-GPU shards / Indexed-Job parallelism (default 8).
#   --gpu-type T        a6000 (default) | a100 | h100. THE single place the per-GPU rules live:
#                       resource key + priority class. h100 => nvidia.com/h100 +
#                       priorityClassName: opportunistic (MANDATORY: h100-limit is Hard 0
#                       with scope PriorityClass NotIn [opportunistic,opportunistic2]).
#                       a6000 => nvidia.com/rtxa6000 at priority 0. NEVER put a priority
#                       class on a non-H100 job. a100 => nvidia.com/a100 at priority 0
#                       PLUS a nodeSelector pinning NVIDIA-A100-SXM4-80GB, because the
#                       nvidia.com/a100 resource also matches PCIe A100 nodes that are
#                       off-limits. a100 is the steady lane: priority 0 holds an actual
#                       8-GPU allocation, whereas h100 (opportunistic, -2e9) is evictable
#                       by anyone — measured 6 preemptions in one 500-sample eval.
#   --prompts-csv PATH  Prompt OVERRIDE csv (sample_dir,prompt) used INSTEAD of each
#                       sample's prompt.txt. Does not touch --gt-base. Build one for the
#                       VBVR-Reorganized bench prompts with
#                       scripts/data/prepare_vbvr_reorg_bench.py.
#   --src-dir PATH      think-gen source the shards run from (default
#                       /outputs/think-gen-src). Point this at an ISOLATED dir whenever
#                       the run depends on harness changes: the shared dir is re-staged
#                       by any concurrent job and the overwrite is silent.
#   --cpu N             CPU per shard (default 1). Eval is inference — no optimizer or
#                       gradient state — so this stays tiny.
#   --mem SIZE          Memory per shard (default 48Gi). FLOOR IS NOT ZERO: 32Gi was tried
#                       and OOMed on the heaviest 1024^2 ~200-frame samples (commit
#                       c4f9f05 raised it to 64Gi), because --offload keeps the ~24 GB
#                       model in CPU RAM per process and VAE decode peaks on top of that.
#                       48Gi keeps ~50% headroom over the known-bad point while freeing
#                       nodes that a 64Gi request excludes (measured: 5 A100 nodes were
#                       rejecting us with "Insufficient memory" at 64Gi).
#   --max-pixels P      Resolution cap in pixels (default 0 = full native, up to
#                       1024^2 = authors' protocol). >0 lowers the score (deviation).
#   --gt-base PATH      Bench root (default /outputs/vbvr-bench).
#   --model-dir PATH    HF-prefetched weights dir (default /outputs/models/Wan2.2-TI2V-5B).
#   --max-wait SECONDS  Scorer's max wait for gen to finish (default 43200 = 12h).
#   --gen-only          Apply only the gen Job (skip scoring).
#   --score-only        Apply only the score Job (gen already ran / running).
#   --dry-run           Render + client-validate, do not apply.
#
# Examples:
#   # Base model, native, 8 shards (the leaderboard-protocol baseline):
#   scripts/eval/launch_vbvr_eval.sh --name ti2v5b-base-native
#   # A full-FT checkpoint:
#   scripts/eval/launch_vbvr_eval.sh --name ti2v5b-ft-step5000 \
#       --dit /outputs/checkpoints/wan22-ti2v5b-vbvr-100k/epoch-1.safetensors
#   # A LoRA checkpoint:
#   scripts/eval/launch_vbvr_eval.sh --name ti2v5b-lora-step2000 \
#       --lora /outputs/checkpoints/wan22-ti2v5b-vbvr-100k-lora/step-2000.safetensors
#   # A14B dual-expert (two adapters, 8 A6000 shards, native res):
#   scripts/eval/launch_vbvr_eval.sh --name a14b-vbvr-100k --a14b \
#       --high-lora /outputs/checkpoints/wan22-a14b-vbvr-100k-high-lora/step-24990.safetensors \
#       --low-lora  /outputs/checkpoints/wan22-a14b-vbvr-100k-low-lora/step-24990.safetensors
set -euo pipefail

RUN_NAME=""
DIT_PATH=""
LORA_PATH=""
LORA_ALPHA="1.0"
A14B=""            # non-empty => Wan2.2-I2V-A14B dual-expert path (--high-lora/--low-lora)
HIGH_LORA=""       # A14B high-noise adapter -> pipe.dit
LOW_LORA=""        # A14B low-noise adapter  -> pipe.dit2
NUM_SHARDS="8"
GPU_TYPE="a6000"
PROMPTS_CSV=""
SRC_DIR="/outputs/think-gen-src"
CPU_PER_SHARD="1"
MEM_PER_SHARD="48Gi"
MAX_PIXELS="0"
GT_BASE="/outputs/vbvr-bench"
MODEL_DIR="/outputs/models/Wan2.2-TI2V-5B"
MODEL_DIR_5B_DEFAULT="/outputs/models/Wan2.2-TI2V-5B"
MAX_WAIT_SECONDS="43200"
MODE="all"     # all | gen | score
DRY_RUN=""
NS="svcl-self-improve"

while [ $# -gt 0 ]; do
  case "$1" in
    --name) RUN_NAME="$2"; shift 2 ;;
    --dit) DIT_PATH="$2"; shift 2 ;;
    --lora) LORA_PATH="$2"; shift 2 ;;
    --a14b) A14B="1"; shift ;;
    --high-lora) HIGH_LORA="$2"; shift 2 ;;
    --low-lora) LOW_LORA="$2"; shift 2 ;;
    --lora-alpha) LORA_ALPHA="$2"; shift 2 ;;
    --shards) NUM_SHARDS="$2"; shift 2 ;;
    --gpu-type) GPU_TYPE="$2"; shift 2 ;;
    --prompts-csv) PROMPTS_CSV="$2"; shift 2 ;;
    --src-dir) SRC_DIR="$2"; shift 2 ;;
    --cpu) CPU_PER_SHARD="$2"; shift 2 ;;
    --mem) MEM_PER_SHARD="$2"; shift 2 ;;
    --max-pixels) MAX_PIXELS="$2"; shift 2 ;;
    --gt-base) GT_BASE="$2"; shift 2 ;;
    --model-dir) MODEL_DIR="$2"; shift 2 ;;
    --max-wait) MAX_WAIT_SECONDS="$2"; shift 2 ;;
    --gen-only) MODE="gen"; shift ;;
    --score-only) MODE="score"; shift ;;
    --dry-run) DRY_RUN="--dry-run=client"; shift ;;
    -h|--help) sed -n '2,40p' "$0"; exit 0 ;;
    *) echo "ERROR: unknown arg '$1'" >&2; exit 2 ;;
  esac
done

[ -n "$RUN_NAME" ] || { echo "ERROR: --name is required" >&2; exit 2; }
if ! printf '%s' "$RUN_NAME" | grep -Eq '^[a-z0-9]([a-z0-9-]*[a-z0-9])?$'; then
  echo "ERROR: --name must be DNS-1123 (lowercase a-z 0-9 '-')" >&2; exit 2
fi
[ "${#RUN_NAME}" -le 40 ] || { echo "ERROR: --name too long (<=40 chars)" >&2; exit 2; }
if [ -n "$DIT_PATH" ] && [ -n "$LORA_PATH" ]; then
  echo "ERROR: --dit and --lora are mutually exclusive" >&2; exit 2
fi
if [ -n "$A14B" ]; then
  # A14B dual-expert path: uses --high-lora/--low-lora, not --dit/--lora.
  if [ -n "$DIT_PATH" ] || [ -n "$LORA_PATH" ]; then
    echo "ERROR: --a14b uses --high-lora/--low-lora, not --dit/--lora" >&2; exit 2
  fi
  # Point at the A14B weights unless the caller overrode --model-dir.
  [ "$MODEL_DIR" = "$MODEL_DIR_5B_DEFAULT" ] && MODEL_DIR="/outputs/models/Wan2.2-I2V-A14B"
elif [ -n "$HIGH_LORA" ] || [ -n "$LOW_LORA" ]; then
  echo "ERROR: --high-lora/--low-lora require --a14b" >&2; exit 2
fi

# GPU target: the SINGLE place the per-GPU rules live (mirrors launch_vlm_cond.sh).
# RULE: priorityClassName=opportunistic is H100-ONLY — Nautilus gates general H100 use
# behind it (h100-limit Hard 0, scope PriorityClass NotIn [opportunistic,opportunistic2]),
# while every other GPU type is ADMITTED at priority 0 and would only become MORE
# preemptible by carrying a priority class. Never set it elsewhere.
case "$GPU_TYPE" in
  a6000) GPU_RESOURCE="nvidia.com/rtxa6000"; PRIORITY=""; GPU_NODESELECTOR="" ;;
  a100)  GPU_RESOURCE="nvidia.com/a100";     PRIORITY=""
         GPU_NODESELECTOR="nodeSelector: {nvidia.com/gpu.product: NVIDIA-A100-SXM4-80GB}" ;;
  h100)  GPU_RESOURCE="nvidia.com/h100";     PRIORITY="priorityClassName: opportunistic"
         GPU_NODESELECTOR="" ;;
  *) echo "ERROR: --gpu-type must be a6000|a100|h100" >&2; exit 2 ;;
esac

# Render to a real flag only when set, so the default eval keeps using prompt.txt.
PROMPTS_CSV_ARG=""
[ -n "$PROMPTS_CSV" ] && PROMPTS_CSV_ARG="--prompts-csv $PROMPTS_CSV"

K8S_DIR="$(cd "$(dirname "$0")/../../k8s" && pwd)"
GEN_TMPL="$K8S_DIR/job-vbvr-eval-gen.yaml"
[ -n "$A14B" ] && GEN_TMPL="$K8S_DIR/job-wan-a14b-eval-gen.yaml"
SCORE_TMPL="$K8S_DIR/job-vbvr-eval-score.yaml"

render() {
  sed -e "s|@@RUN_NAME@@|$RUN_NAME|g" \
      -e "s|@@NUM_SHARDS@@|$NUM_SHARDS|g" \
      -e "s|@@DIT_PATH@@|$DIT_PATH|g" \
      -e "s|@@LORA_PATH@@|$LORA_PATH|g" \
      -e "s|@@HIGH_LORA@@|$HIGH_LORA|g" \
      -e "s|@@LOW_LORA@@|$LOW_LORA|g" \
      -e "s|@@LORA_ALPHA@@|$LORA_ALPHA|g" \
      -e "s|@@MAX_PIXELS@@|$MAX_PIXELS|g" \
      -e "s|@@GT_BASE@@|$GT_BASE|g" \
      -e "s|@@MODEL_DIR@@|$MODEL_DIR|g" \
      -e "s|@@MAX_WAIT_SECONDS@@|$MAX_WAIT_SECONDS|g" \
      -e "s|@@GPU_RESOURCE@@|$GPU_RESOURCE|g" \
      -e "s|@@PRIORITY@@|$PRIORITY|g" \
      -e "s|@@CPU@@|$CPU_PER_SHARD|g" \
      -e "s|@@MEM@@|$MEM_PER_SHARD|g" \
      -e "s|@@PROMPTS_CSV_ARG@@|$PROMPTS_CSV_ARG|g" \
      -e "s|@@GPU_NODESELECTOR@@|$GPU_NODESELECTOR|g" \
      -e "s|@@SRC_DIR@@|$SRC_DIR|g" \
      "$1"
}

apply() {
  local tmpl="$1" what="$2"
  if [ -n "$A14B" ]; then
    echo "=== $what (run='$RUN_NAME', A14B, shards=$NUM_SHARDS, max_pixels=$MAX_PIXELS, high='${HIGH_LORA:-base}', low='${LOW_LORA:-base}', model_dir='$MODEL_DIR') ==="
  else
    echo "=== $what (run='$RUN_NAME', shards=$NUM_SHARDS x $GPU_TYPE, ${CPU_PER_SHARD}cpu/${MEM_PER_SHARD}, max_pixels=$MAX_PIXELS, dit='${DIT_PATH:-BASE}', lora='${LORA_PATH:-none}') ==="
  fi
  render "$tmpl" | kubectl apply -n "$NS" $DRY_RUN -f -
}

case "$MODE" in
  all)   apply "$GEN_TMPL" "generation"; apply "$SCORE_TMPL" "scoring (waits for gen)" ;;
  gen)   apply "$GEN_TMPL" "generation" ;;
  score) apply "$SCORE_TMPL" "scoring (waits for gen)" ;;
esac

if [ -z "$DRY_RUN" ]; then
  echo
  echo "Launched. Watch:    kubectl get pods -n $NS -l run=$RUN_NAME -o wide"
  echo "Gen progress:       kubectl logs -n $NS -l run=$RUN_NAME,task=vbvr-eval-gen --tail=5 --prefix"
  echo "Result (when done): /outputs/eval/$RUN_NAME.results.log"
fi
