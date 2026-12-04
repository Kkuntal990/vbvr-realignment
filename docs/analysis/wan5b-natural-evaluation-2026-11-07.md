# Wan 5B Blender and Omni evaluation — 2026-11-07

Status: two smoke cases completed and scored; the remaining eighteen are submitted.

The owner selected the base Wan-AI/Wan2.2-TI2V-5B for this run. The A14B/LTX
checkpoint campaign is separate. Blender uses the repaired `blender-closure-r2`
release; Omni/photoreal uses `prompts-r15`. Generation reads only the first frame,
exact prompt and clip timing, never reference answers or videos.

## Scoring scope

The frozen upstream-compatible natural EvalKit at commit
`18d0e31163f73a1e34fca21c576f337b5849d640` supports G-131 and O-15:
five cases per family per domain, twenty total. The other 98 families remain
unsupported. Retain all 500 inventory rows per domain, report missing and
unmeasurable predictions explicitly, and leave the full benchmark score null.

The 768-pixel reference controls still expose detector failures: photoreal
G-131/00002 scores zero on its own resized reference, and two bounce reference
cases are unmeasurable. Photoreal O-15/00001 scores approximately 0.215.
Thus even the supported-subset numbers are development diagnostics, not validated
benchmark accuracy. Full controls and their exact scores are saved under
`outputs/wan5b-natural-20261107/resolution-controls-768/`.

## Execution and evidence

Use 768-square letterboxing, native clip duration at 24 FPS, seed 1, 50 steps,
CFG 5 and sigma shift 5. DiffSynth is pinned to
`a205acb1f907cf49e1065f90cde372260a06ed5a`. The twelve model files were fully
SHA-256 verified on CPU before cluster admission. The local fallback download
also matches all twelve hashes, pinned to Hugging Face revision
`921dbaf3f1674a56f47e83fb80a34bac8a8f203e`.

The A100 smoke started after earlier pools could not schedule. It requests one
A100-SXM4-80GB with equal requests/limits, priority zero, no added tolerations
and a finite deadline. Both smoke outputs decoded and scored successfully; two nine-case batches
were launched after visual inspection and measured inference utilization. The idle local RTX 4090 fallback is prepared but has
not generated anything; its CPU-offload profile is distinct and must not be
mixed with cluster outputs.

The generation and collection guards pass 31 tests. Run evidence, settings,
source fingerprints, receipts, control results and logs live under
`outputs/wan5b-natural-20261107/`. Frozen cluster source is `src-768/`; local
fallback source is `src-local/`. Neither profile changes the release datasets.

## Smoke result

Both selection cases G-131/00000 score 0.0. Blender generation took 68.695 seconds
and photoreal 184.029 seconds; peak allocated GPU memory was 25.43/25.60 GiB.
Visual inspection shows object manipulation and deformation rather than correct
candidate selection. Preserve these model failures. The complete smoke telemetry
contains 67 samples, including startup; 23 inference-active samples average
99.913% utilization. Startup includes shared-storage loading and is not excluded
from the raw evidence. Batch jobs amortize this overhead over nine cases each.

Evidence: `smoke-scores/summary.json`, `smoke-inspection.json`, and
`cluster-workers/smoke/` under the run directory. These two zeroes are preliminary
smoke results, not final per-domain numbers.

## Current execution status

The remaining 18 cases are queued in `wan5b-natural-batch0-a40-20261107`
(nine cases, one A40, 500m CPU) and `wan5b-natural-batch1-a100-20261107`
(nine cases, one A100 SXM4 80GB, one CPU). Both retain 40 GiB RAM, equal
requests/limits, finite four-hour deadlines and the same frozen generation
profile. The A40 CPU request follows measured smoke CPU use below half a core.
There are no overlapping assignments or automatic generation retries.

The local 4090 fallback was not launched: a final availability check found an
unrelated workload using it. That workload was left untouched. Local model and
runtime preparation are preserved for future use; no local model scores exist.

`monitor_batches.py` is running as a detached CPU collector, with its PID recorded
in `monitor-process.json`. It waits for the two jobs, starts a finite CPU-only collection pod on demand,
fetches completed outputs,
validates and combines their fingerprints, and invokes the frozen evaluator into
`final-scores/summary.json`. On successful collection/scoring it removes this
run's cluster jobs and staging pod. It stops on generation failure or deadline;
read `batch-monitor.log` and `batch-status.json` for progress. No final supported-
subset mean is available while these jobs remain queued.

The earlier staging helper was removed after the smoke was collected. The
collector provisions `wan5b-natural-collect-20261107` only after both batch jobs
succeed, avoiding an idle CPU helper throughout the queue wait.
