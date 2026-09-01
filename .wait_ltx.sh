#!/bin/bash
# Watch BOTH LTX submissions (H100 opportunistic + A100 priority-0 fallback) and emit a
# line on each meaningful event: status change, per-clip completion, failure signature,
# terminal state.  Silence must not be able to mean "crashed" or "preempted".
#
# Traps already hit by earlier versions of this script, all fixed here:
#  * the label selector can match a terminating pod from a previous submission alongside
#    the live one, so two status words arrive as one and a healthy Pending run reads
#    "terminal" -- take the newest non-Terminating pod only;
#  * a grep over the whole log re-matches every line on every poll, so one completed clip
#    would notify forever -- diff against what has already been reported.
JOBS="ltx-families-h100 ltx-families-v1"
seen=$(mktemp)
now=$(mktemp)
state=$(mktemp)
trap 'rm -f "$seen" "$now" "$state"' EXIT
live=1

while [ "$live" -gt 0 ]; do
  live=0
  for job in $JOBS; do
    line=$(kubectl get pods -n svcl-self-improve -l job-name="$job" \
             --sort-by=.metadata.creationTimestamp --no-headers 2>/dev/null \
           | grep -v Terminating | tail -1)
    pod=$(echo "$line" | awk '{print $1}')
    s=$(echo "$line" | awk '{print $3}')
    [ -z "$s" ] && continue
    live=$((live + 1))
    prev=$(grep "^$job " "$state" 2>/dev/null | awk '{print $2}')
    if [ "$s" != "$prev" ]; then
      echo "$job: $s ($pod)"
      grep -v "^$job " "$state" > "$state.tmp" 2>/dev/null; mv "$state.tmp" "$state"
      echo "$job $s" >> "$state"
    fi
    if [ "$s" = "Running" ]; then
      kubectl logs -n svcl-self-improve "$pod" --tail=400 2>/dev/null | tr '\r' '\n' \
        | grep -E "seed=.* -> |FAILED|Traceback|OutOfMemory|generated, .* failed" \
        | sed "s/^/[$job] /" | sort -u > "$now"
      comm -13 "$seen" "$now"
      cat "$now" "$seen" 2>/dev/null | sort -u > "$seen.tmp"; mv "$seen.tmp" "$seen"
    fi
  done
  [ "$live" -eq 0 ] && { echo "no live LTX pods"; break; }
  sleep 90
done
