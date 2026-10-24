# Requested checkpoint evaluation — approval proposal

**Prepared, not launched.** Evaluate the owner's four training variants at approximately
50K and 200K examples for **Wan2.2-I2V-A14B and LTX-2.3 I2V**. This replaces the earlier
broad API-model shopping list for this campaign. No paid API lane is proposed.
The current evaluator supports diagnostic results; semantic qualification remains pending.
**Latest owner sequencing:** finish adapting the evaluator and its smoke/control
tests before investigating training configurations or starting real model evaluation.
The [CPU semantic implementation/smokes](semantic-pilots/results.md) now completed
181 tests (one skipped) and 150 actual video/control attempts without runtime
errors. Human semantic qualification remains open. The subsequent
[training-provenance investigation](checkpoint-forensics.md) recovered rank 32
for every available adapter but not the exact base revisions, DiffSynth commit,
alpha/scaling or FPS. This remains a deferred proposal, not a request to launch
with guessed settings.

## Frozen checkpoint inventory

Authenticated metadata was checked on 2026-10-23 against
[`xvreason/video-reasoning-generalization-diffsyn@1899fc75d6a5c6649a156d1d7da8edfa9be3c890`](https://huggingface.co/xvreason/video-reasoning-generalization-diffsyn/tree/1899fc75d6a5c6649a156d1d7da8edfa9be3c890).
The exact paths, sizes and LFS SHA-256 values are in
[`checkpoint-campaign-20261023.json`](../../../configs/natural_evalkit/checkpoint-campaign-20261023.json).
No weight tensor payload was downloaded. A later header-only audit inspected
all 21 files needed by the 14 available configurations; its
[shape/provenance receipts](checkpoint-header-audit.json) complement this inventory.

| Architecture | Variant | 50K step | 200K step |
|---|---|---:|---:|
| Wan2.2-I2V-A14B | vbvr | 1563 | 6252 |
| Wan2.2-I2V-A14B | vbvr-revised | **missing** | 6250 |
| Wan2.2-I2V-A14B | vbvr-inst | 1563 | 6252 |
| Wan2.2-I2V-A14B | vbvr-reason-only | 1563 | 6252 |
| LTX2.3-I2V | vbvr | 1563 | 6252 |
| LTX2.3-I2V | vbvr-revised | **missing** | 6250 |
| LTX2.3-I2V | vbvr-inst | 1563 | 6252 |
| LTX2.3-I2V | vbvr-reason-only | 1563 | 6252 |

At the owner-reported global batch size 32, these steps represent 50,016, 200,064,
and 200,000 examples respectively. This arithmetic does not verify the training
sampler, epochs, gradient accumulation or unique-example count. Both revised runs
start at available step 3125 (100,000 examples); **do not relabel it as 50K**.
**Owner decision received:** keep both revised 50K cells pending and evaluate the
14 available configurations. No 100K substitution is included. This resolves campaign
membership. Training-config investigation followed the evaluator engineering
smokes; the later model-smoke budget decision remains pending.

Wan requires matching **high_noise and low_noise** adapters for every cell.
LTX requires the corresponding **train** adapter. The checkpoint repository has
no training configuration or model card. Header inspection established LoRA factor
dimension **32**, BF16, 400 A/B pairs per Wan expert and 1,152 pairs per LTX adapter.
LTX includes audio and cross-modal attention factors; a video-only target-module
filter would silently omit saved tensors. Base-weight revisions, exact DiffSynth
commit, alpha/scaling and training FPS still need original run provenance.
Reachable model-repository history was squashed; inspected older local Wan recipes
are not evidence for these four-variant batch-32 runs. The owner does not know the
config location; the completed investigation and precise missing fields are
recorded for follow-up with the training-run maintainer.
Selecting current upstream defaults cannot establish compatibility with these runs.

## Inputs and comparison

Use the frozen domain-transfer release
`8cc7fba02ab8a61d14b1a831e2d788a3d6231d24`: abstract r1, Blender r1, photoreal r15,
500 paired items each. Candidate prompt edits are not applied. If edits are approved,
freeze a new prompt profile before generation and report it as a separate condition.
Use one preregistered seed/draw per item initially; retain failures and never select
the best clip. All 16 requested cells imply **24,000 outputs per draw**; the 14
available cells imply **21,000** (10,500 per architecture), before duration support.

Only `generation_inputs.jsonl` and the corresponding first frames enter the generator.
Reference videos, final frames, answers and recovered state remain evaluator-side.
Receipts record exact prompt/image hashes, base and adapter hashes, DiffSynth/container
identity, scheduler/steps/CFG/negative prompt, adapter scales, seed/draw, GPU type/count,
wall time/peak VRAM, requested and actual geometry/FPS/frame count, output hash and failure.
Inference settings are held fixed across the four variants and two training sizes
within each architecture; architecture-specific settings must be disclosed.

Proposed pilot geometry is **384×384**, matching the named training resolution.
Fit the entire image with uniform resizing and letterboxing; record offsets and
content box, and preserve all task objects. Photoreal 16:9 becomes 384×216 content
inside that canvas. This is a declared resolution-limited diagnostic condition;
small labels may become unreadable and must be inspected in the pilot. Do not crop
the first frame or distort its aspect. Native-aspect or higher-resolution runs are
separate conditions if the pilot exposes unreadable cues.

Keep the raw model video. For diagnostic scoring, a separately hashed evaluation
view removes **only the declared padding** and restores the original content aspect;
record the inverse transform and inspect first-frame alignment. Otherwise the old
square-resizing scorer would compare a letterboxed prediction with a differently
distorted reference. Preserve raw and derived hashes and report content generated in
the padding separately. This view preparation must be tested during the smoke before
using its scores; it is not a change to the frozen legacy scoring formula.

**Duration policy:** propose a reference-duration-matched run at an explicitly fixed,
training-compatible FPS, rounding upward to each adapter's verified temporal quantum.
No reference is shortened. The `209f` directory is a training-length label, not proof
of an inference maximum. The pilot must test the longest reference (27.25 seconds)
and a long Blender reference. If either adapter cannot support the requested horizon,
retain that row as `generation_unsupported` with zero operational contribution; report
supported-duration strata and the full 500 denominator. Do not silently use an 8-second
clip for a longer task. There are 86 photoreal references longer than 8 seconds.
A fixed-209-frame campaign could be an explicitly approved secondary time-budget
experiment, not a substitute for this duration policy.

Primary diagnostics compare training variants within the same architecture/domain/
prompt/scorer profile. Paired family-bootstrap contrasts are available, with fixed
denominators and unresolved-measurement bounds. Cross-domain score differences remain
descriptive until task equivalence, references and instruments are qualified; no
aggregate semantic leaderboard is proposed from the current diagnostic scores.

## Proposed first approval: ten-clip resource and compatibility smoke

Use `vbvr/step-1563` for each architecture on the same five inputs:

1. G-131/00000 abstract.
2. G-131/00000 Blender.
3. G-131/00000 photoreal.
4. O-22/00001 Blender (long Blender decode footprint).
5. O-58/00000 photoreal (654 frames, 27.25 seconds).

Ten clips total; no automatic expansion. Verify both Wan branches load, LTX adapter
compatibility, input integrity, readable cues, native/output timing, complete decode,
LoRA application and receipt-to-evaluator joins. Run one GPU at a time on H100
opportunistic capacity, or A100 **SXM4** regular capacity, namespace `svcl-self-improve`,
no tolerations. Reuse `/outputs/models` through `model_paths`; stage source to a new
versioned directory after approval. No job is submitted by this proposal.

Proposed hard smoke allocation: **6 single-GPU hours total**, including setup,
with **30 minutes per generation attempt**, ten attempts maximum, no automatic retry.
If a long clip exceeds memory/time, preserve the failed attempt and revise the
full-run support/cost estimate. An unexpected need for multiple GPUs requires a new
budget proposal. Source/config resolution is a prerequisite, not a billable experiment.

## Cost estimate and its uncertainty

There is no matching A14B/LTX-2.3 throughput measurement in this workspace. The four
older TI2V-5B smoke outputs used different prompts and cannot supply that estimate.
The following are **planning sensitivity assumptions**, not measured performance or
provider price quotes. Times are the average total GPU-minutes per generated clip,
including any CPU-offload slowdown; 25% contingency covers setup and bounded retries
in a separately approved full campaign.

| Assumed Wan / LTX minutes per clip | 14 available cells, GPU-hours | With 25% contingency | Illustrative cash at $4/GPU-hour |
|---|---:|---:|---:|
| 2 / 0.5 | 437.5 | 546.9 | $2,188 |
| 5 / 2 | 1,225 | 1,531.3 | $6,125 |
| 10 / 5 | 2,625 | 3,281.3 | $13,125 |

Formula: `10,500 × (Wan_minutes + LTX_minutes) / 60`, multiplied by 1.25 for
contingency. With all 16 cells, corresponding totals with contingency are **625,
1,750 and 3,750 GPU-hours**. Multiply again by the number of draws. Unsupported
durations reduce generation work but remain in the denominator. Longer supported
clips may exceed these scenarios; the ten-clip pilot must replace the assumptions
with measured architecture/length/geometry bins before full-campaign approval.

The cluster's internal billing rate is unknown: actual monetary estimate is
`GPU-hours × approved allocation rate`, plus storage/egress if charged. API cost is
**$0** under this proposal. The smoke cap would be $24 only under the illustrative
$4 rate. CPU scoring is separately measured in the diagnostic run receipts and is
not counted as GPU time. At 5–20 MB per encoded clip, 21,000 outputs would occupy
approximately 105–420 GB before receipts and caches; this is also an assumption to
replace with the pilot's observed bitrate.

**Deferred approval scope:** the ten-clip model smoke and its six-GPU-hour cap, after
the evaluator adaptation/smoke gate and training-configuration investigation.
Full generation, prompt edits, video repairs,
publishing and uploads remain separate decisions. The start prompt explicitly
requires approval before generating anything; this is why the work stops at a
reviewable proposal rather than launching the requested checkpoints now.
