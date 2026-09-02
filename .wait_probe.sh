#!/bin/bash
# Emit a line on each meaningful photoreal-probe event: status changes per shard, the
# rendered path, the confirming manifest line, and failures. Silence must not mean crashed.
seen=$(mktemp)
now=$(mktemp)
state=$(mktemp)
trap 'rm -f "$seen" "$now" "$state"' EXIT
live=1

while [ "$live" -gt 0 ]; do
  live=0
  for pod in $(kubectl get pods -n svcl-self-improve -l task=photoreal-probe \
                 --no-headers -o custom-columns=:metadata.name 2>/dev/null); do
    s=$(kubectl get pod -n svcl-self-improve "$pod" --no-headers 2>/dev/null | awk '{print $3}')
    [ -z "$s" ] && continue
    case "$s" in Running|Pending|ContainerCreating) live=$((live + 1)) ;; esac
    prev=$(grep "^$pod " "$state" 2>/dev/null | awk '{print $2}')
    if [ "$s" != "$prev" ]; then
      echo "$pod: $s"
      grep -v "^$pod " "$state" > "$state.tmp" 2>/dev/null; mv "$state.tmp" "$state"
      echo "$pod $s" >> "$state"
    fi
    if [ "$s" = "Running" ]; then
      kubectl logs -n svcl-self-improve "$pod" --tail=200 2>/dev/null | tr '\r' '\n' \
        | grep -E "ground_truth.mp4|samples: .*motion_blur|Error|Traceback|CUDA|real[[:space:]]" \
        | sed "s|^|[$pod] |" | sort -u > "$now"
      comm -13 "$seen" "$now"
      cat "$now" "$seen" 2>/dev/null | sort -u > "$seen.tmp"; mv "$seen.tmp" "$seen"
    fi
  done
  [ "$live" -eq 0 ] && { echo "photoreal-probe: all shards terminal"; break; }
  sleep 60
done
