#!/usr/bin/env bash
# Bound both decoding and encoding threads for single-output campaign commands.
set -euo pipefail
for option in "$@"; do
  if test "$option" = -version || test "$option" = -h || test "$option" = -help; then
    exec /usr/bin/ffmpeg "$@"
  fi
done
args=("$@")
destination="${args[-1]}"
unset 'args[-1]'
exec /usr/bin/ffmpeg -threads 2 -filter_threads 1 -filter_complex_threads 1 \
  "${args[@]}" -threads 2 "$destination"
