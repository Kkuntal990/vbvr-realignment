#!/bin/bash
# usage: render.sh NAME ARCH CONFIG SHARD SHARDS DEADLINE_SECONDS CPU MEMORY [EXCLUDE_NODES(comma list)] [EXTRA]
# Pins (inputs.json and src.sha256 hashes, per-arch model identity) live here, not in the controller.
set -euo pipefail
export NAME=$1 ARCH=$2 CONFIG=$3 SHARD=$4 SHARDS=$5 DEADLINE=$6 CPU=$7 MEMORY=$8
export EXCLUDE_NODES=${9:-none} EXTRA=${10:-}
export INPUTS_SHA=1009d3af09debe948604cc141ea540b00eb66f65fd730349348b53c16b014182
case "$ARCH" in
  wan) export IDENTITY=/outputs/natural-ckpt-a14b-vbvr200k-20261123/bf16-precast/model-identity-wan-bf16.json ;;
  ltx) export IDENTITY=$(cat "$(dirname "$0")/ltx-identity.pin") ;;
  *) echo "unknown arch $ARCH" >&2; exit 1 ;;
esac
# One frozen worker source per architecture ($RUN/src-<arch>/, hashes in src-<arch>.sha256):
# a worker edit changes the run fingerprint, so LTX work must never touch the Wan source.
export SRCDIR=src-$ARCH
PIN="$(dirname "$0")/$SRCDIR.sha256.pin"
[ -s "$PIN" ] || { echo "no frozen source pin $PIN" >&2; exit 1; }
export SRC_SHA=$(cat "$PIN")
[[ "$CONFIG" == "$ARCH"-* ]] || { echo "config $CONFIG is not $ARCH" >&2; exit 1; }
[ ${#NAME} -le 63 ] || { echo "job name too long" >&2; exit 1; }
envsubst '${NAME} ${ARCH} ${CONFIG} ${SHARD} ${SHARDS} ${DEADLINE} ${CPU} ${MEMORY} ${EXCLUDE_NODES} ${EXTRA} ${INPUTS_SHA} ${SRC_SHA} ${SRCDIR} ${IDENTITY}' < "$(dirname "$0")/job-template.yaml"
