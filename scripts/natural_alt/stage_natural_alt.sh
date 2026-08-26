#!/usr/bin/env bash
# Stage the CCNF+ route onto the PVC through the cheap monitor pod (never a GPU pod).
#
#   (a) source  : git archive of the worktree HEAD -> /outputs/think-gen-src-natural-alt
#                 (its own dir: /outputs/think-gen-src and the Editto/track dirs are other
#                 routes' and must not be touched)
#   (b) inputs  : outputs/natural-alt/input/<fam>/... -> /outputs/natural-alt/input/<fam>/...
#                 (symlinks followed, nothing excluded; the tree is fully local-owned so the
#                 destination is replaced, not merged)
#
# Idempotent: both destinations are removed and re-extracted on every run.
#
# `git archive HEAD` ships COMMITTED files only. Uncommitted work under scripts/natural_alt
# or k8s/natural-alt is NOT staged in the default mode -- the script REFUSES to stage in
# head mode while any of those paths is dirty (a run whose manifests point at a runner that
# never reached the PVC dies after the 5 min pip install). Pass --worktree to ship the
# working tree instead (tracked + untracked, .gitignore respected), which is what you want
# while the route is still being built; the COMMIT/SOURCE_COMMIT markers then record the
# HEAD SHA plus a 'worktree' flag so no report can quote it as a freeze commit.
#
# Both markers are written: SOURCE_COMMIT (read by report_ccnf.py / ccnf_controls.py as the
# freeze SHA) and COMMIT (legacy name).
#
# Usage:
#   scripts/natural_alt/stage_natural_alt.sh [--worktree] [--skip-src] [--skip-input]
set -euo pipefail
# macOS bsdtar ships ._* AppleDouble sidecars unless told not to; they would land in
# <fam>/images/ and match the dataset's images/*.png glob.
export COPYFILE_DISABLE=1

NS=svcl-self-improve
POD=think-gen-mon
SRC_DEST=/outputs/think-gen-src-natural-alt
INPUT_PARENT=/outputs/natural-alt
INPUT_DEST="${INPUT_PARENT}/input"

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LOCAL_INPUT="${REPO}/outputs/natural-alt/input"

MODE=head
DO_SRC=1
DO_INPUT=1
for arg in "$@"; do
  case "$arg" in
    --worktree) MODE=worktree ;;
    --skip-src) DO_SRC=0 ;;
    --skip-input) DO_INPUT=0 ;;
    -h|--help) sed -n '2,20p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

kexec() { kubectl exec -i "$POD" -n "$NS" -- sh -c "$1"; }

echo "=== monitor pod ==="
kubectl get pod "$POD" -n "$NS" -o custom-columns=NAME:.metadata.name,STATUS:.status.phase --no-headers

if [[ "$DO_SRC" == 1 ]]; then
  echo "=== (a) source -> ${SRC_DEST} (mode: ${MODE}) ==="
  dirty="$(git -C "$REPO" status --porcelain -- scripts/natural_alt k8s/natural-alt tests scripts/themes src || true)"
  if [[ "$MODE" == head && -n "$dirty" ]]; then
    echo "REFUSING head-mode staging: the paths below are not in HEAD and would not be staged" >&2
    echo "$dirty" >&2
    echo "         commit them (a freeze SHA needs a commit), or re-run with --worktree" >&2
    exit 3
  fi
  kexec "rm -rf ${SRC_DEST} && mkdir -p ${SRC_DEST}"
  if [[ "$MODE" == head ]]; then
    git -C "$REPO" archive --format=tar HEAD | kexec "tar -x -C ${SRC_DEST}"
    git -C "$REPO" rev-parse HEAD | kexec "cat > ${SRC_DEST}/COMMIT && cp ${SRC_DEST}/COMMIT ${SRC_DEST}/SOURCE_COMMIT"
  else
    # Tracked + untracked-but-not-ignored files; .venv/outputs/docs are ignored so they
    # never ride along. -z/--null keeps captions-with-spaces style paths safe.
    git -C "$REPO" ls-files -z -co --exclude-standard \
      | tar -C "$REPO" --null -T - -cf - \
      | kexec "tar -x -C ${SRC_DEST}"
    # A worktree stage is NOT a freeze: the marker carries the HEAD SHA with a suffix so the
    # reports record '<sha>-worktree' and nobody quotes it as a frozen commit.
    { printf '%s-worktree\n' "$(git -C "$REPO" rev-parse HEAD)"; } \
      | kexec "cat > ${SRC_DEST}/SOURCE_COMMIT && cp ${SRC_DEST}/SOURCE_COMMIT ${SRC_DEST}/COMMIT"
  fi
  kexec "test -f ${SRC_DEST}/scripts/natural_alt/run_ccnf_smoke.py && echo 'runner staged' \
         || { echo 'MISSING runner in staged source' >&2; exit 1; }"
  kexec "cat ${SRC_DEST}/SOURCE_COMMIT; find ${SRC_DEST}/scripts/natural_alt ${SRC_DEST}/k8s/natural-alt -type f 2>/dev/null | sort"
fi

if [[ "$DO_INPUT" == 1 ]]; then
  echo "=== (b) inputs ${LOCAL_INPUT} -> ${INPUT_DEST} ==="
  if [[ ! -d "$LOCAL_INPUT" ]]; then
    echo "no local input tree at ${LOCAL_INPUT}; build it first (ccnf_fit_plate / layout / csv)" >&2
    exit 1
  fi
  for fam in O-24 O-32 G-21 O-15; do
    if [[ ! -f "${LOCAL_INPUT}/${fam}/images/plate.png" ]]; then
      echo "WARNING: ${fam}/images/plate.png missing locally -- that family will not run" >&2
    fi
  done
  kexec "rm -rf ${INPUT_DEST} && mkdir -p ${INPUT_PARENT}"
  # -h follows symlinks (outputs/ itself is a symlink, and abstract/ twins may be links).
  tar -C "$(dirname "$LOCAL_INPUT")" -chf - input | kexec "tar -xf - -C ${INPUT_PARENT}"
  kexec "find ${INPUT_DEST} -maxdepth 2 | sort; echo; echo files: \$(find ${INPUT_DEST} -type f | wc -l); du -sh ${INPUT_DEST}"
fi

echo "STAGE_NATURAL_ALT_COMPLETE"
