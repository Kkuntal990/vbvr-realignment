#!/usr/bin/env bash
# Stage the bench500-blender worktree's source onto the PVC through the think-gen-mon pod.
#
# What is staged: every git-tracked file plus every new (untracked) file under scripts/,
# configs/, docs/, k8s/, src/ and tests/ -- including the ones .gitignore hides (docs/ is
# ignored on this branch but the interface doc must travel with the code). Never staged:
# outputs/, .venv/, assets-local/, __pycache__/, *.pyc, .DS_Store.
#
# Destinations (anything else is refused, so a typo can never hit the Omni run's
# /outputs/think-gen-src-bench500):
#   default                 /outputs/think-gen-src-blender500              (production)
#   --tag TAG               /outputs/bench500-blender/src-snapshots/TAG     (probe snapshot)
#   --dest PATH             PATH, which must be one of the two forms above
#
# The archive is extracted into <dest>.staging-<pid>, file counts are compared, and only then
# swapped into place. Snapshots are immutable: an existing snapshot is refused without --force.
# Production is refused while a b500-render/b500-state/b500-probe job has active pods
# (running shards re-read scripts per unit) unless --force. A STAGED.json manifest (git sha,
# dirty flag, file count, archive sha256, time) is written into the destination.
#
# Usage:
#   scripts/bench500/stage_src.sh [--tag TAG | --dest PATH] [--force] [--dry-run] [--pod POD]
set -euo pipefail

NS=svcl-self-improve
POD=think-gen-mon
PROD=/outputs/think-gen-src-blender500
SNAP_ROOT=/outputs/bench500-blender/src-snapshots
DEST=""
FORCE=0
DRY=0
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

die() { echo "stage_src: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --tag) [ $# -ge 2 ] || die "--tag needs a value"; DEST="$SNAP_ROOT/$2"; shift 2 ;;
    --dest) [ $# -ge 2 ] || die "--dest needs a value"; DEST="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --pod) [ $# -ge 2 ] || die "--pod needs a value"; POD="$2"; shift 2 ;;
    -h|--help) sed -n '2,23p' "$0"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done
DEST="${DEST:-$PROD}"
DEST="${DEST%/}"

# --- destination policy -------------------------------------------------------------------
KIND=""
if [ "$DEST" = "$PROD" ]; then
  KIND=production
else
  case "$DEST" in
    "$SNAP_ROOT"/*)
      TAG="${DEST#"$SNAP_ROOT"/}"
      [[ "$TAG" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$ ]] || die "bad snapshot tag: '$TAG'"
      KIND=snapshot ;;
    *) die "refusing destination '$DEST' (allowed: $PROD or $SNAP_ROOT/<tag>)" ;;
  esac
fi

# --- file list ----------------------------------------------------------------------------
WORK="$(mktemp -d "${TMPDIR:-/tmp}/b500-stage.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
LIST="$WORK/files.txt"
(
  cd "$REPO"
  git ls-files --cached --others --exclude-standard
  for d in scripts configs docs k8s src tests; do
    if [ -d "$d" ]; then find "$d" \( -type f -o -type l \); fi
  done
) | grep -Ev '(^|/)(outputs|\.venv|assets-local|__pycache__)(/|$)|\.pyc$|(^|/)\.DS_Store$' \
  | sort -u > "$WORK/candidates.txt"
: > "$LIST"
while IFS= read -r f; do
  # git ls-files --cached still lists files deleted from the worktree; keep only real ones.
  if [ -e "$REPO/$f" ] || [ -L "$REPO/$f" ]; then printf '%s\n' "$f" >> "$LIST"; fi
done < "$WORK/candidates.txt"
NFILES=$(wc -l < "$LIST" | tr -d ' ')
[ "$NFILES" -gt 0 ] || die "no files to stage"

GIT_SHA=$(git -C "$REPO" rev-parse HEAD)
GIT_BRANCH=$(git -C "$REPO" rev-parse --abbrev-ref HEAD)
DIRTY=$(git -C "$REPO" status --porcelain --untracked-files=no | wc -l | tr -d ' ')
mkdir -p "$WORK/meta"

# --- archive ------------------------------------------------------------------------------
# COPYFILE_DISABLE stops macOS tar adding ._ AppleDouble files; --no-xattrs/--no-mac-metadata
# keep GNU tar in the pod from warning about unknown extended headers.
TARFLAGS=()
if tar --version 2>/dev/null | grep -q bsdtar; then TARFLAGS=(--no-xattrs --no-mac-metadata); fi
COPYFILE_DISABLE=1 tar ${TARFLAGS[@]+"${TARFLAGS[@]}"} -c -f "$WORK/src.tar" -C "$REPO" -T "$LIST"
if command -v shasum >/dev/null; then TAR_SHA=$(shasum -a 256 "$WORK/src.tar" | cut -d' ' -f1)
else TAR_SHA=$(sha256sum "$WORK/src.tar" | cut -d' ' -f1); fi
TAR_BYTES=$(wc -c < "$WORK/src.tar" | tr -d ' ')
cat > "$WORK/meta/STAGED.json" <<EOF
{
  "schema": "bench500-staged-src/v1",
  "kind": "$KIND",
  "dest": "$DEST",
  "git_sha": "$GIT_SHA",
  "git_branch": "$GIT_BRANCH",
  "tracked_files_modified": $DIRTY,
  "files": $NFILES,
  "archive_sha256": "$TAR_SHA",
  "archive_bytes": $TAR_BYTES,
  "staged_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "staged_from": "$(hostname)"
}
EOF
COPYFILE_DISABLE=1 tar ${TARFLAGS[@]+"${TARFLAGS[@]}"} -r -f "$WORK/src.tar" -C "$WORK/meta" STAGED.json

echo "stage_src: $NFILES files ($TAR_BYTES bytes, sha256 ${TAR_SHA:0:12}) -> $DEST [$KIND]"
echo "stage_src: git $GIT_BRANCH@${GIT_SHA:0:9}, $DIRTY modified tracked file(s)"
if [ "$DRY" = 1 ]; then
  awk -F/ '{print $1}' "$LIST" | sort | uniq -c
  exit 0
fi

# --- running-job guard (production only) --------------------------------------------------
if [ "$KIND" = production ] && [ "$FORCE" = 0 ]; then
  ACTIVE=$(kubectl get jobs -n "$NS" \
    -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.active}{"\n"}{end}' \
    | awk '$1 ~ /^b500-(render|state|probe)/ && $2 > 0 {print $1}' || true)
  [ -z "$ACTIVE" ] || die "active jobs read $PROD: $(echo $ACTIVE) (use --force or --tag)"
fi

# --- extract + verify + swap in the monitor pod -------------------------------------------
EXPECT=$((NFILES + 1))
kubectl exec -i "$POD" -n "$NS" -- sh -c '
set -eu
DEST="$1"; KIND="$2"; FORCE="$3"; EXPECT="$4"
TMP="$DEST.staging-$$"
if [ "$KIND" = snapshot ] && [ -e "$DEST" ] && [ "$FORCE" != 1 ]; then
  echo "snapshot $DEST already exists (snapshots are immutable; use a new tag or --force)" >&2
  cat > /dev/null
  exit 17
fi
mkdir -p "$(dirname "$DEST")"
rm -rf "$TMP"
mkdir -p "$TMP"
tar -x -C "$TMP" -f -
GOT=$(find "$TMP" \( -type f -o -type l \) | wc -l)
if [ "$GOT" -ne "$EXPECT" ]; then
  echo "file count mismatch: staged $GOT, expected $EXPECT" >&2
  rm -rf "$TMP"
  exit 18
fi
if [ -e "$DEST" ]; then
  rm -rf "$DEST.old-$$"
  mv "$DEST" "$DEST.old-$$"
fi
mv "$TMP" "$DEST"
rm -rf "$DEST.old-$$"
echo "stage_src: extracted $GOT files into $DEST"
' _ "$DEST" "$KIND" "$FORCE" "$EXPECT" < "$WORK/src.tar"
