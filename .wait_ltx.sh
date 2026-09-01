#!/bin/bash
# Emit a line on each meaningful LTX run event: scheduling, per-clip progress, failure
# signatures, and the terminal state.  Silence must not be able to mean "crashed".
prev=""
while true; do
  s=$(kubectl get pods -n svcl-self-improve -l job-name=ltx-families-v1 --no-headers 2>/dev/null | awk '{print $3}')
  if [ -z "$s" ]; then echo "ltx-families-v1: pod gone"; break; fi
  if [ "$s" != "$prev" ]; then echo "ltx-families-v1 status: $s"; prev="$s"; fi
  case "$s" in
    Running)
      kubectl logs -n svcl-self-improve -l job-name=ltx-families-v1 --tail=40 2>/dev/null \
        | grep -E "has LTX2Pipeline|call params|preflight|seed=.* -> |FAILED|Traceback|Error|OutOfMemory|CUDA|generated, .* failed|PromptEnhancerError|LtxEnvironmentError" \
        | tail -4
      sleep 60 ;;
    Pending|ContainerCreating) sleep 30 ;;
    *) echo "ltx-families-v1 terminal: $s"; break ;;
  esac
done
