# WAN evaluation plan and TODOs

Status correction, 2026-10-26: the owner subsequently requested deletion of the
WAN jobs. The session's `wan5b-domain-smoke-20261026` Job and staging pod were
deleted before any generation was verified. Model evaluation remains stopped.
Blender prompt/reference repair is complete in
`outputs/vbvr-domain-transfer-blender-r2`; all temporary rendering resources were
removed. Future input bundles must be rebuilt against that root and its hashes.
The earlier launch checklist below is historical; natural-domain EvalKit
adaptation remains unfinished and no model jobs are active.

Updated 2026-10-26: the owner selected **Wan2.2-TI2V-5B** for the first test and
authorized implementation, tests and job launch, subject to utilization policies.
The first run uses the base 5B model across revised-prompt abstract VBVR, Blender,
and natural Omni. A14B and LTX-2.3 remain later phases.

**Active first test**

- [x] Implement the safe five-item generation bundle and base-5B runner in
  `scripts/eval/wan_domain_smoke.py`.
- [x] Test prompt/image identity, duration conversion, aspect preservation, full
  decode, resume validation and evaluator integration. The initial relevant
  suites passed 88 local tests and 65 sibling evaluator tests.
- [x] Prepare three G-131/00000 inputs plus O-22/00001 Blender and O-58/00000
  photoreal. Generate 49, 49, 121, 365 and 657 frames respectively at 24 FPS.
- [x] Inspect first-frame previews at 384 square with letterboxing; task objects
  remain in frame. This is a reduced-resolution engineering diagnostic.
- [ ] Finish CPU-only dependency preparation and full base-weight hashing.
- [ ] Launch the five attempts on one A100 SXM4, with one CPU, 48 GiB RAM, no
  tolerations or priority class, zero automatic retries and a three-hour deadline.
  Record GPU utilization and release the CPU staging helper after use.
- [ ] Fully decode generated videos, score in isolated CPU environments, preserve
  the complete 500-item domain inventories, and record diagnostic results.

The October 23 checkpoint tree contains only A14B and LTX families. No matching
5B four-variant/50K/200K adapters are verified. A14B adapters are incompatible with
the 5B backbone; the initial base-model run is not a training-variant comparison.
The official [5B model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B)
documents image-to-video support at 24 FPS. Reuse the existing tested DiffSynth
`a205acb` path and record the local base weights by content hashes.

The remaining matrix and detailed TODOs below describe the later checkpoint
campaign. They do not delay or expand the authorized five-video 5B test.

`../think-gen` resolves to this repository. Generation integration belongs here;
the existing domain evaluator is in `../VBVR-EvalKit-natural`. Conditioning work
in `../think-gen-conditioning` is outside this campaign.

**Later checkpoint experiment matrix**

Use the same frozen 500 paired items in each domain from
`xvreason/VBVR-domain-transfer@8cc7fba02ab8a61d14b1a831e2d788a3d6231d24`:
abstract `prompts-r1`, Blender `prompts-r1`, photoreal/Omni `prompts-r15`.
This is the proposed interpretation of “revised prompts with abstract VBVR.”
The old 409-item Omni snapshot and older Reorganized prompt overrides are separate
conditions. Candidate prompt edits from the October 23 review remain unapplied.

Every checkpoint receives identical evaluation prompts within each domain;
`vbvr-revised` describes its training variant, not a different evaluation prompt.

| Training variant | Approximately 50K | Approximately 200K |
|---|---|---|
| `vbvr` | step 1563 | step 6252 |
| `vbvr-revised` | Pending, absent in October 23 inventory | step 6250 |
| `vbvr-inst` | step 1563 | step 6252 |
| `vbvr-reason-only` | step 1563 | step 6252 |

The same availability was recorded for both architectures. Revalidate before
execution; the public web lookup could not access the checkpoint repository in
this planning turn. Reuse the authenticated, pinned
[checkpoint manifest](../configs/natural_evalkit/checkpoint-campaign-20261023.json).
At reported global batch 32: 1563 × 32 = 50,016; 6252 × 32 = 200,064;
6250 × 32 = 200,000. These are nominal examples processed, not verified unique
training examples. Never substitute revised step 3125 as 50K.

Seven available WAN configurations × three domains × 500 items = **10,500 planned
outputs per draw**, with 1,500 additional outputs if revised 50K becomes available.
LTX later adds the same counts. Propose one fixed seed per item initially, without
best-of selection. A base-model control is useful but is an optional additional
configuration, outside these counts.

**Existing components to reuse**

| Component | Existing implementation | Remaining work |
|---|---|---|
| Dual-expert WAN loading | `scripts/eval/run_vbvr_bench.py::build_pipeline_a14b` | Verify new exports and account for every adapter key |
| Sharded generation launcher | `scripts/eval/launch_vbvr_eval.sh`, `k8s/job-wan-a14b-eval-gen.yaml` | Manifest inputs, explicit settings, source/environment pins, resource profiling |
| Generation receipts and resume validation | `scripts/eval/omni_evalkit_wan_smoke.py` | Generalize beyond its four-item TI2V-5B smoke and old Omni manifest |
| Domain import and scoring | Sibling `VBVR-EvalKit-natural`, `vbvr_domains`, `run_domain_evaluation.py` | Connect generation receipts to its prediction contract |
| Checkpoint evidence | October 23 campaign manifest and `checkpoint-forensics.md` | Refresh inventory and resolve remaining provenance |

The older generator strips prompt text, permits prompt fallback, resumes on file
existence, center-crops forced geometry, and uses raw reference frame count with
a separately fixed output FPS. These behaviors need explicit handling for this
campaign. The old launcher's score job also needs replacement/routing to the
domain evaluator. The prior TI2V-5B smoke does not establish A14B compatibility.

**Later checkpoint implementation TODOs**

- [ ] **1. Freeze campaign inputs and checkpoint identities.** Refresh authenticated
  metadata, pin repository revision and artifact hashes, and require matching
  high/low-noise WAN files at the same step. Verify the three manifests have 500
  unique items, 100 families, matching paired IDs, exact prompt and image hashes,
  and explicit prompt revisions. Missing revised-50K remains pending. Deliver a
  WAN campaign config and a preflight inventory report.

- [ ] **2. Resolve and pin the WAN inference recipe.** Reuse the completed
  provenance investigation rather than repeat its broad search. Rank 32/BF16 is
  established; exact base revisions, DiffSynth trainer revision, training
  alpha/scaling, FPS and preprocessing remain unresolved. Bind recoverable run
  artifacts to the saved hashes. If provenance stays unavailable, propose a
  fully specified compatibility experiment and label it accordingly. Record
  inference merge strength separately from training alpha. No guessed setting
  becomes a claim of exact reproduction.

- [ ] **3. Add a manifest-driven WAN generation runner.** Reuse the A14B builder
  and the smoke runner's provenance/resume pattern. Consume only generation
  inputs and first frames; keep answers, final frames, reference video content
  and recovered state evaluator-side. Planner-supplied duration/geometry metadata
  may be used under the frozen protocol. Require exact prompt coverage and audit
  tokenizer truncation. Emit `record_id`, input hashes, output hash, status,
  seed, model/adapter identities, settings, timing, GPU and memory measurements.
  Match the sibling evaluator's current contract, not the older smoke JSONL schema.

- [ ] **4. Make spatial and temporal policy explicit.** Proposed initial smoke:
  the earlier 384×384 diagnostic profile, uniform resizing with letterboxing,
  and reference-duration matching at a declared compatible FPS. Record transforms
  and inspect small cues; use native-aspect/higher-resolution profiles if needed.
  Keep raw videos and separately hashed scorer views that remove only declared
  padding. Round frame counts using the verified model constraint and measure
  actual output duration. Do not interpret `209f` as an inference maximum, copy
  24-fps frame counts into a 16-fps output, or silently shorten long tasks.
  Unsupported attempts remain explicit rows. Freeze the full-campaign profile
  after the smoke; scores from changed profiles remain separate.

- [ ] **5. Connect generation to scoring and reporting.** Use a pinned abstract
  task-specific backend and separately pinned natural diagnostic workers; record
  exact backend choice, source and dependencies. Preserve all 500 expected rows
  and distinguish generation failures, missing outputs, unmeasurable cases and
  evaluator errors. Keep unresolved-measurement bounds and coverage alongside
  scores. Natural semantic headline scores stay unavailable until the existing
  qualification work passes. Run manifests must not claim original-prompt
  leaderboard equivalence for revised-prompt abstract inputs.

- [ ] **6. Add meaningful CPU checks and launch preparation.** Test expert pairing,
  missing/wrong IDs, exact multiline prompts, hash mismatches, aspect/timing
  transforms, failure accounting, deterministic shard coverage, and interrupted
  output recovery. Resume only after validating receipt/config/output hashes and
  full decode; publish videos atomically. Keep generation and scoring environments
  isolated. Render jobs without launching, remove obsolete tolerations, use
  versioned isolated source directories, and verify H100/A100 scheduling rules.
  Pin the actual source bundle including required working-tree changes.

- [ ] **7. Run the first WAN compatibility smoke after implementation review.**
  Start with `vbvr/step-1563`, both experts, on five inputs: G-131/00000 in all
  three domains, O-22/00001 Blender, and O-58/00000 photoreal (27.25 seconds).
  Validate adapter application, both expert branches, input fidelity, complete
  decode, geometry/timing, and scoring joins. Proposed initial cap: one GPU at a
  time, five attempts, 30 minutes per attempt, three GPU-hours including setup,
  no automatic retries. This is a proposed bound, not measured throughput.
  A timeout or OOM is a support result to investigate, not a silent truncated clip.

- [ ] **8. Smoke all available WAN checkpoints.** Check every adapter pair loads
  without unexplained omissions and generate one fixed item per domain per
  configuration (21 outputs, reusing matching first-smoke outputs). Measure
  runtime/VRAM by duration and geometry, including the stress inputs from step 7.
  Produce the full-run resource estimate from these measurements. Proceed when
  receipts, resume, decoding, scoring dispatch and coverage checks pass; model
  task failures themselves do not indicate a broken harness.

- [ ] **9. Run and compare the full WAN matrix.** Execute the frozen campaign with
  bounded concurrency and retries that preserve attempt history. Report per-domain
  overall/ID/OOD and per-family scores, coverage and failures. Predeclare paired
  contrasts: each training variant versus `vbvr` at matched training size, and
  200K versus 50K within variant. Use paired family-bootstrap intervals and treat
  OOD as the primary transfer endpoint. Mark revised-50K contrasts unavailable.
  Do not pool domains into one semantic leaderboard. Log outputs in `experiments.md`
  and produce a comparison table plus a fixed-sample review gallery.

- [ ] **10. Add LTX-2.3 after WAN passes.** Reuse manifests, receipt schema,
  orchestration and scorers; add the architecture-specific generation adapter,
  preprocessing/timing constraints and dependency pins. Account for all saved
  audio and cross-modal LoRA factors as well as video factors. Repeat compatibility
  and resource smokes before its full matrix. Disclose architecture-specific
  settings in WAN/LTX comparisons.

**Decisions before the later full campaign**

The proposed defaults are the frozen r1/r1/r15 prompt profiles, seven available
WAN cells with revised-50K pending, one draw per item, and a bounded WAN-only
smoke before full generation. The implementation should support native geometry
as well as the proposed 384-square smoke profile; full-run geometry and compute
allocation depend on measured readability, duration support and resource use.
Human semantic qualification remains a separate prerequisite for benchmark
accuracy claims, while diagnostic engineering evaluation can proceed.

The research rationale for retaining task-specific verification is consistent
with [VBVR-Pro, arXiv:2608.26105v2](https://arxiv.org/abs/2608.26105v2), surfaced
again by Paper Lantern (112 unique papers explored in this targeted query).
That evidence does not validate our natural-image perception or references.
The specific staging sequence and smoke sizes above are local engineering choices.

Prior context: [model proposal](analysis/evalkit-natural-2026-10-23/model-evaluation-proposal.md),
[checkpoint forensics](analysis/evalkit-natural-2026-10-23/checkpoint-forensics.md),
[evaluator integration results](analysis/evalkit-natural-2026-10-23/integration-results.md),
and [semantic pilot results](analysis/evalkit-natural-2026-10-23/semantic-pilots/results.md).
This draft changes the older proposal's simultaneous WAN/LTX smoke into WAN first.
