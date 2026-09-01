#!/bin/bash
# Emit one line when the LTX-2.5 staging job reaches a terminal state.
while true; do
  s=$(kubectl get pods -n svcl-self-improve -l job-name=stage-ltx25 --no-headers 2>/dev/null | awk '{print $3}')
  if [ -z "$s" ]; then echo "stage-ltx25: pod gone"; break; fi
  case "$s" in
    Running|ContainerCreating|Pending) sleep 30 ;;
    *) echo "stage-ltx25 terminal: $s"; break ;;
  esac
done
