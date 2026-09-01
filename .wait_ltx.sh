#!/bin/bash
# Emit a line on each meaningful LTX run event: scheduling, per-clip completion, failure
# signatures, and the terminal state.  Silence must not be able to mean "crashed".
#
# Two traps this script has already hit, both fixed here:
#  * the label selector can match a terminating pod from a previous submission alongside
#    the live one, so two status words arrive as one and a healthy Pending run reads
#    "terminal" -- take the newest non-Terminating pod only;
#  * a grep over the whole log re-matches every line on every poll, so one completed clip
#    would notify forever -- diff against what has already been reported.
prev=""
seen=$(mktemp)
now=$(mktemp)
trap 'rm -f "$seen" "$now"' EXIT

while true; do
  line=$(kubectl get pods -n svcl-self-improve -l job-name=ltx-families-v1 \
           --sort-by=.metadata.creationTimestamp --no-headers 2>/dev/null \
         | grep -v Terminating | tail -1)
  pod=$(echo "$line" | awk '{print $1}')
  s=$(echo "$line" | awk '{print $3}')
  if [ -z "$s" ]; then echo "ltx-families-v1: no live pod"; break; fi
  if [ "$s" != "$prev" ]; then echo "ltx-families-v1 status: $s ($pod)"; prev="$s"; fi
  case "$s" in
    Running)
      kubectl logs -n svcl-self-improve "$pod" --tail=400 2>/dev/null | tr '\r' '\n' \
        | grep -E "seed=.* -> |FAILED|Traceback|OutOfMemory|generated, .* failed" \
        | sort -u > "$now"
      comm -13 "$seen" "$now"
      cp "$now" "$seen"
      sleep 120 ;;
    Pending|ContainerCreating) sleep 30 ;;
    *) echo "ltx-families-v1 terminal: $s ($pod)"; break ;;
  esac
done
