#!/bin/bash
# Emit a line on each meaningful event of the guided ground-truth run: status change,
# per-clip completion, failure signature, terminal state. Silence must not mean "crashed".
#
# Traps fixed here from earlier versions: take the newest non-Terminating pod (a leftover
# terminating pod makes two status words read as one), and diff against what has already
# been reported (a grep over the whole log re-notifies every completed clip on every poll).
prev=""
seen=$(mktemp)
now=$(mktemp)
trap 'rm -f "$seen" "$now"' EXIT

while true; do
  line=$(kubectl get pods -n svcl-self-improve -l job-name=ltx-guided-v1 \
           --sort-by=.metadata.creationTimestamp --no-headers 2>/dev/null \
         | grep -v Terminating | tail -1)
  pod=$(echo "$line" | awk '{print $1}')
  s=$(echo "$line" | awk '{print $3}')
  if [ -z "$s" ]; then echo "ltx-guided-v1: no live pod"; break; fi
  if [ "$s" != "$prev" ]; then echo "ltx-guided-v1: $s ($pod)"; prev="$s"; fi
  case "$s" in
    Running)
      kubectl logs -n svcl-self-improve "$pod" --tail=400 2>/dev/null | tr '\r' '\n' \
        | grep -E " -> /outputs.*guided_|FAILED|Traceback|OutOfMemory|generated, .* failed|import OK" \
        | sort -u > "$now"
      comm -13 "$seen" "$now"
      cp "$now" "$seen"
      sleep 120 ;;
    Pending|ContainerCreating) sleep 30 ;;
    *) echo "ltx-guided-v1 terminal: $s ($pod)"; break ;;
  esac
done
