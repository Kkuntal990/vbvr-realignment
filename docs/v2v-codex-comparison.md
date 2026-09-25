# Full-video editing comparison — 2026-09-04

Worktree: `../vbvr-natural-domain-v2v-codex`; branch: `natural-domain-v2v-codex`.
Started from `natural-frontier-v2v` at `f9680c6`, with its uncommitted source,
configs, tests and experiment log copied without altering the original worktree.

## Current status — 2026-09-06

**Cosmos3 native transfer completed: 5/5 videos saved and fully decoded locally.**
The job `natural-v2v-codex-cosmos3-race-quad24-v9-mem32` ran on four RTX 3090s
and reached Kubernetes `Complete=True` at **2026-09-06 07:51:17 UTC** (00:51 PDT).
No H100 and no model training were used. The batch completion marker is present.
Aleph 2.0 and Kling 3.0 Omni have not been called: credentials/access and an
approved spending limit are still missing. Historical status entries below
describe earlier attempts, not additional currently queued generation jobs.

O-17 already fails endpoint-colour fidelity: the generated final blob is pale
pink, whereas the parameter-matched generator clip and Arm C require cyan,
RGB `[0,144,161]`. G-12 and O-15 have visual quality concerns; neither has
passed a task-fidelity gate. Successful MP4 generation is not dataset acceptance.

All five files are H.264/yuv420p at 24 FPS and pass full FFmpeg decoding:

| Family | Decoded frames | Resolution | Duration | Initial inspection |
|---|---:|---|---:|---|
| G-12 collection | 145 | 640×640 | 6.041667 s | Block-like rover; anchor itself is a block proxy |
| O-15 billiards | 121 | 640×640 | 5.041667 s | Ball moves; outline/highlights/markings fluctuate |
| O-17 merging | 121 | 640×640 | 5.041667 s | **Fails final colour:** pink instead of cyan |
| O-18 refraction | 105 | 640×640 | 4.375 s | Extending ray; largely retains Arm C tank appearance |
| O-32 rolling ball | 125 | 832×480 | 5.208333 s | Broad J-path visible; close to already-photographic source |

These are sampled-frame observations, not full temporal semantic scores. O-18
and O-32 have not passed exact trajectory/physics gates. The HTML gallery shows
all five Cosmos outputs, source clips/anchors and available historical LTX/VACE.
Only Cosmos ran in this batch: **5/15 planned new provider/family cells**, not a
completed three-model comparison. Exact executed wrapper scripts are retained
under `diagnostics/active-v9-code`; the newer local step-logging hook was not
staged into this run. The native diffusion cache remained enabled throughout.

### Reference provenance correction

The supplied legacy files named `abstract_ground_truth.mp4` for the four
Blender-based families were themselves themed rerenders, not unmodified VBVR
originals. The gallery no longer calls those files original ground truth.
Parameter-matched generator originals were recovered from
`think-gen-natural-domain-gates/outputs/theme-smoke/probe` for G-12, O-15,
O-17 and O-18. Task ID, generator, parameters, parameter hash, seed and Git
provenance match the supplied sample metadata. Browser copies preserve original
frame count, dimensions and frame rate; full decode passes. O-17 was additionally
visually checked against its colour/endpoint metadata.

O-32's supplied baseline is visually abstract and its SHA-256 matches the
`abstract_video_sha256` recorded in the Arm C provenance. Its generator metadata
is unavailable; it is labelled as a hash-matched abstract source, not a
parameter-verified generator original. **Membership of the held-out 500-example
test set is not established for any of these smoke items.**

These changes affect the review baselines only. The active job's photographic
anchors, Arm C edge/appearance controls and sampling settings are unchanged.

## Scope and evidence

Five existing items: G-12 collection, O-15 billiards, O-17 colour merging,
O-18 refraction, O-32 rolling ball. One initial candidate per model/item.
No training. No H100. This is a pipeline comparison, not a clean model-only ablation.

Planned models:

- Cosmos3-Nano, native **transfer** workflow, not the earlier prefix/I2V backend.
- Runway Aleph 2.0 editing — blocked until hosted credentials/access are configured.
- Kling VIDEO 3.0 Omni editing — blocked until hosted credentials/access are configured.

The prior LTX/VACE clips are historical references with different conditioning,
prompts and in some cases timebases. Do not interpret their differences as a
controlled estimate of model quality.

## Inputs

`prepare_v2v_comparison.py` reads the original Arm C clips and photographic edits
under the frontier worktree's `outputs/natural-frontier-motion-track/source`.
It reuses the recorded source-to-original-photo homography, then resizes once to
Cosmos's 480-tier bucket: 640×640, or 832×480 for O-32. The reference and controls
share this coordinate system. Registration remains approximate and requires review.
Small uncovered border regions use the photograph, not black or invented padding.

Every original Arm C frame survives nearest-frame conversion to 24 fps. This is
not the prior 81-frame trajectory resampling. Original durations and timestamp
indices are written to each manifest. Cosmos gets a 4k+1 sequence with 0–3 cloned
end frames, explicitly reported; no motion interpolation or trajectory smoothing.
The hosted RGB edit input includes the same cloned tail so new providers have
identical frame counts and timebases.

Cosmos inputs:

- Photographic first frame, `num_first_chunk_conditional_frames=1`.
- Full sharp Canny video, weight 0.8.
- Full low-frequency RGB appearance video, weight 0.2. This is spatial appearance
  reduction, **not temporal motion blur**. It is a separate stream from sharp edges.
- Appearance-only edit instruction, CFG 3, control guidance 1.5, shift 10,
  50 steps, seed 20260904, shared control/target temporal positions.

Controls are H.264 lossless 4:4:4. Review videos are H.264/yuv420p/faststart.
All these are heuristic settings to test, not established accuracy guarantees.
O-17's specified colour transition may conflict with real pigment physics;
photographic plausibility must not silently change its required answer.

Additional interpretation limits from the executed `sample_outputs.json`:

- The shared negative prompt contains `changed colours` and `disappearing
  objects`. These broad prohibitions can conflict with legitimate colour
  subtraction/merging or collection events. A future prompt revision should
  prohibit **unrequested** changes while explicitly allowing source-timeline
  events. This run is not changed mid-batch; prompt causality is not isolated.
- Full-video controls are learned conditioning, not hard trajectory or colour
  guarantees. Appearance weight 0.2 and edge weight 0.8 are a single heuristic
  setting, not an established optimum.
- One seed per family and default diffusion caching are used. These results
  cannot establish the model's best achievable quality or a model-only ranking.

## Execution and review

Official framework pinned to `0fe093eafbac390ffb7906a6f4ed9f558fe42c4c`.
The installation follows the official notebook's dependency group; installing
training dependencies does not train the model. Guardrails remain enabled.

Cluster root: `/outputs/natural-v2v-codex`.
Setup job: `natural-v2v-codex-cosmos3-setup-local-v2` (CPU only).
The CLI import check passed manually on the CPU setup pod (`CLI_READY`). A100
requests remained pending and were canceled before running. The current queued
job is `natural-v2v-codex-cosmos3-flex48-v3`, requesting one A6000/A40/L40/L40S/
RTX 6000 Ada, 2 CPU and 64 GiB host RAM. No H100 and no duplicate render job.
Generation and 48 GB memory fit have **not yet been validated**.

Shared-storage packing is very slow. The GPU job first tries an internal stream
of the tested CPU installation, verifies compression integrity before extracting,
and rebuilds the identical pinned environment locally if the CPU pod has expired.
It does not wait indefinitely for a setup marker or use a partial PVC archive.

The first setup job was stopped after its Git process was observed in disk sleep
(`folio_wait_bit_common`) on shared storage. Its partial files were retained.
Replacement setup clones and installs on node-local `/workspace`, then packs the
environment for the GPU job. Other environments and model directories are untouched.

The first node-local install completed dependency installation but failed the
CLI import check: Transformer Engine 2.12's CUDA-12 no-toolkit fallback searched
`nvidia/cudart` rather than the installed `nvidia/cuda_runtime`. The v2 job
supplies documented library-search paths; it does not modify model code or
disable guardrails. It archives the installed environment before CLI checks
so an import failure does not require another dependency download.
The archive emitted a concurrent-file-change warning during the separate CLI
check; do not consume it without a completed marker and integrity validation.

As of 2026-09-04, there are **0/15 new generated outputs**. The comparison page
contains prepared inputs and labeled historical results, not a completed new
model comparison. Aleph and Kling remain blocked on secure hosted credentials
and a user-approved spending limit; neither provider has been called.

Local review: `outputs/v2v-comparison/index.html`, built by
`build_v2v_comparison.py`. Missing provider outputs are explicitly marked; source
clips and photographic anchors are never presented as new generated results.

Acceptance is unmeasured until generated videos are checked for:

1. Playback/container integrity and full temporal coverage.
2. Object count/identity/colour, trajectories, event order/timing and final state.
3. Photographic quality, temporal artifacts and physical plausibility.

Coherent unrelated background motion is not automatically a failure. New
task-bearing objects, changed answers and unmeasurable semantics cannot pass.

## 2026-09-05 recovery

The v3 job obtained an NVIDIA L40 (46,068 MiB) and loaded the model, but failed
before the first sample while importing TorchCodec: missing `libnppicc.so.12`.
The prior CLI-only preflight did not exercise this lazy video-decoder import.
No video was produced, and memory fit during sampling remains untested.

The v4 recovery keeps PyTorch 2.10.0+cu128 and all model/control settings fixed,
but installs TorchCodec 0.10.0 from PyTorch's CPU wheel index using `--no-deps`.
The pinned Cosmos helper defaults to CPU decoding, so GPU media decoding is
unnecessary. `preflight_cosmos_transfer.py` decodes every frame of all 15
RGB/edge/appearance streams through that helper and checks counts/fps/shapes.
Run this on a CPU job first, then repeat in the GPU runtime before model loading.
CPU preflight v6 passed all 15 streams (all frames decoded, expected counts,
dimensions and 24 fps), after ignoring macOS `._*.json` sidecars just as the native
inference glob does. Report: `outputs/v2v-comparison/diagnostics/preflight-cpu.json`.
Eleven local tests pass, including a regression test for those sidecars.
Generation v4 is relaunched; results remain pending.

### v4 result and v5 corrections

Two RTX 3090s were allocated after A100 and single-48-GB requests remained pending.
Native FSDP/context sharding loaded the checkpoint and the real-media preflight
passed in the GPU container. Generation then failed at control `.cuda()` upload
with `CUDA driver error: unknown error` (both ranks). No video was produced.
The logs are retained as `diagnostics/generate-v4-dual24-failed.log`.

The same log exposed a timing bug before sampling: native transfer prioritizes
`vision_path` FPS over the explicit sample FPS; PNG is reported as 1 fps, so the
145-frame G-12 clip was described as 145 seconds. This would invalidate timing.
v5 losslessly wraps the **same photographic pixels** as one FFV1 frame in an MKV
carrying 24 fps. Only one anchor frame remains conditioned; RGB/edge/appearance
videos are unchanged. The local pixel-identity regression passes, and runtime
preflight checks every actual anchor against its original PNG.

v5 uses the standard CUDA allocator instead of expandable segments as a diagnostic
change, not a proven root cause. Before checkpoint loading, `check_cosmos_cuda.py`
tests NCCL (multi-GPU), a 17 GiB/card buffer, and uploads at the largest control
shape. Twelve local tests pass. A100, flex48 and dual24 candidates use a shared
non-blocking flock; only the first can run, and queued losers are canceled once
it starts. No H100, no hosted provider requests, no model training.

### v5 preflight rejection / v6 timing fix

The FFV1 carrier passed local OpenCV pixel-identity tests but failed the runtime
TorchCodec assertion for exactly one frame at 24 fps. The assertion did not log
the returned metadata, so the precise container-metadata mismatch is not yet
measured. This workaround is **abandoned**; carrier files remain diagnostic
artifacts, not current conditioning inputs. The CUDA upload test was not reached.

v6 restores the original PNG and uses `run_cosmos_transfer.py`, a narrow wrapper
around native inference. It modifies only the transfer module's media-reader
binding: image anchors return an undefined timebase (0), causing the unmodified
transfer fallback to use the declared sample FPS (24). Pixels, real-video FPS,
model weights, sampling and output encoding are untouched. Runtime preflight
uses the same wrapper and checks effective FPS plus actual anchor pixel equality.
Eighteen local tests pass. Standard allocator/GPU pressure preflight are retained.

The next dual-GPU pod was rejected before startup by the node's device plugin:
NVLink allocation failed because a GPU was reported lost. This is direct evidence
of a hardware/node problem on `hcc-chase-shor-c4705.unl.edu`; it is now excluded
via this task's node affinity only. No cluster node was cordoned or retagged.
The earlier CUDA unknown error may have been related; allocator causality is
not established. The replacement is `race-dualflex-v6-safe`.

CPU integration job `preflight-v7-png` completed successfully with the v6 wrapper:
all five original PNG anchors are pixel-identical and resolve to 24 fps through
the native loader; all 1,851 source/control frames decode fully. Report retained
as `diagnostics/preflight-cpu-png-v6.json`. The dual-card request was subsequently
reduced to 32 GiB host RAM based on observed ~12 GiB checkpoint-loading residency;
its name is now `race-dualflex-v6-mem32`. A100/flex48 retain 64 GiB. GPU upload and
video generation remain pending; this CPU pass is not a generation result.

### v6 execution / v7 container-affinity fix

V6 obtained two RTX 3090s on `ry-gpu-01.sdsc.optiputer.net` (driver 595.71.05).
All media checks passed, including original PNG pixels/effective FPS=24. Both
GPU-pressure probes passed at 18.66 GiB/card, demonstrating working control
uploads on this node with the standard allocator. Startup then failed at native
`os.sched_setaffinity(... Device.get_cpu_affinity())` with EINVAL on rank 0.
No model loading or generation occurred in this attempt.

V7 constrains NVML's preferred CPU mask to the process's allowed cpuset; an empty
intersection falls back to the already-allowed CPUs, never widening permissions.
The GPU preflight now uses native distributed initialization with this same fix.
Twenty-one local tests pass. CUDA preflight also writes per-rank diagnostic JSON.

### v7 actual VAE OOM / v8 scheduling

The v7 two-3090 worker passed native initialization and all media/upload checks,
then loaded the model successfully. Its real G-12 prompt confirms the PNG timing
fix: 6.0 seconds at 24 FPS, not 145 seconds at 1 FPS. Actual VAE encoding exceeded
24 GiB/card (824 MiB requested, 227 MiB free); no clip was produced. This is a
capacity failure, not another decoder or driver-import problem. Retained log:
`outputs/v2v-comparison/diagnostics/generate-v7-vae-oom.log`.

v8 candidates use one A100-80GB, one 48GB GPU, or four 24GB cards with native
FSDP=4/CP=4. Only the first worker obtains the shared batch lock. The sample
duration, 24 FPS timebase, photo, full controls and sampling settings are
unchanged. Memory fit during sampling remains unvalidated; outputs remain
0/5 Cosmos candidates, not accepted natural ground truth.

### v8/v9 actual-upload diagnostics

v8 loaded with ~10 GiB/card on four RTX 3090s, but failed at real-control upload
with `cudaErrorUnknown` on every rank. No VAE/sampling step ran; the error does
not establish another OOM or a faulty node. The retained log is
`diagnostics/generate-v8-upload-failed.log`.

v9 validates real normalized G-12 edge/appearance tensor uploads rather than
only dummy float32 tensors. At the native transfer boundary it uses contiguous
storage (logical values asserted identical), synchronizes CUDA before/after
upload, and prints diagnostic markers. `CUDA_LAUNCH_BLOCKING=1` helps locate
asynchronous errors. This is still a diagnostic remedy pending execution;
22 local tests and scoped Ruff pass. All experimental settings remain intact.

### Live scheduler resource correction

The September 6 UTC node inventory contradicts the old generic-GPU scheduling
note for A6000/A40: these nodes advertise `nvidia.com/rtxa6000` and
`nvidia.com/a40`, respectively, not allocatable `nvidia.com/gpu`. Dedicated
manifests now request the actual resources. RTX PRO 6000 Blackwell nodes also
advertise `nvidia.com/rtx6000bw` (compatibility not yet tested). No H100 is used.
The corrected A6000 request scheduled immediately on `k8s-a6000-01.csus.edu`
and exited because the quad24 batch lock was already held. This proves only
the allocation route, not A6000 inference or memory fit.

After ~10 minutes pending, quad24 v9 was resized to 2 CPU/32 GiB based on the
observed ~20 GiB host residency in v8, and started on
`hcc-chase-shor-c4709.unl.edu`. All still-pending alternatives were canceled.

### First completed candidate — G-12, 2026-09-06 06:28 UTC

v9 passed actual transfer upload and VAE encoding; all 50 UniPC steps completed
in 27m23s. The apparently silent progress bar was buffered until its newline;
the completed log contains every step. This was not a demonstrated deadlock.
The model's existing diffusion cache is active (many cached steps are faster);
it was not disabled or newly tuned for this comparison.

G-12 is copied locally under `results/cosmos3/G-12/`. Full FFmpeg decode passed;
ffprobe confirms H.264/yuv420p, 640x640, 145 frames, 24 FPS, 6.041667s, matching
the padded spec. A one-second contact sheet shows motion, but the rover remains
a simplified white block. The photographic anchor itself contains a tan block
proxy, so this is not a clean test of realism with a realistic rover anchor.
This is a technically valid candidate, **not** accepted natural ground truth or
evidence of improved reasoning. O-15 began at 06:29 UTC; four outputs remain.
At that checkpoint, generation remained incomplete; no other candidate was
generating alongside the lock-holding v9 worker.

## Primary references

- [Cosmos 3 transfer notebook](https://github.com/NVIDIA/cosmos/blob/main/cookbooks/cosmos3/generator/transfer/run_video_transfer_with_cosmos_framework.ipynb)
- [Cosmos transfer implementation](https://github.com/NVIDIA/cosmos-framework/blob/0fe093eafbac390ffb7906a6f4ed9f558fe42c4c/cosmos_framework/inference/transfer.py)
- [Aleph 2.0 Edit Studio](https://help.runwayml.com/hc/en-us/articles/51683104370451-Creating-with-Edit-Studio)
- [Kling 3.0 Omni guide](https://kling.ai/quickstart/klingai-video-3-omni-model-user-guide)
