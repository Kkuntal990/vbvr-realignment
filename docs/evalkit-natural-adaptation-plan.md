# VBVR EvalKit adaptation design for Blender and Omni evaluation

Date: **2026-10-23**. Current status, **2026-11-02**: **upstream natural adaptation
in progress; first two task families implemented and smoke-tested**.

> Execution update, 2026-11-02: the `hybrid-natural` backend now adapts upstream
> G-131 and O-15, covering 20 of the target 1,000 natural references. Six control
> runs retain all inventory rows; 100/100 abstract parity comparisons and 190
> tests pass (one skipped). Selection rejects every frozen control; bounce still
> has tracking/counting failures. These are development diagnostics, not model
> accuracy or completed natural qualification. See
> [first upstream natural results](analysis/evalkit-natural-2026-11-02/results.md).
> Imports use local Blender `blender-closure-r2` and unchanged photoreal
> `prompts-r15`; the original release pins below remain historical provenance.

> **Owner direction, 2026-10-26 — upstream approach takes priority.** Adapt the
> existing `merge-pro-eval` task evaluators to natural inputs. Preserve their actual
> scoring formulas, criteria, weights and per-task hybrid selection; concentrate
> changes on data access, domain-native perception and required metadata. The older
> natural scorer remains a historical diagnostic, and the independent semantic
> predicate pilots are deferred research. The expanded human-review study in §5.1
> is not a prerequisite for this core adaptation or its smoke tests. Targeted review
> remains useful for ambiguous mappings and failed controls. The
> [upstream alignment record](analysis/evalkit-natural-2026-10-26/upstream-alignment.md)
> identifies the implementation gap and governs conflicting earlier recommendations.
> WP0–WP7 remain the work packages; their scope corrections below take precedence.

> Execution addendum, 2026-10-23: this document remains the design of record; the
> status above and unchecked todos describe its original planning baseline.
> [Integration results](analysis/evalkit-natural-2026-10-23/integration-results.md)
> records implementation, actual smoke/control results and remaining gates by WP.
> Use the sibling evaluator's `docs/natural-eval.md` for implemented CLI syntax.
> The owner selected 14 available checkpoint configurations, with both revised
> 50K cells pending, and directed us to finish adaptation and evaluator smoke tests
> before investigating training configurations or starting real model evaluation.
> [Native semantic pilot continuation](analysis/evalkit-natural-2026-10-23/semantic-pilots/results.md)
> records the later five extractors and 150 CPU smoke attempts; G3 remains open.
> [Checkpoint forensics](analysis/evalkit-natural-2026-10-23/checkpoint-forensics.md)
> records the subsequent rank recovery and unresolved training provenance.
> This addendum does not replace the plan or waive semantic qualification gates.

Adapt `Zane-ZYQiu/VBVR-EvalKit` at `merge-pro-eval` to evaluate predictions for our
**500 Blender and 500 Omni photoreal items with their corresponding released prompts**.
Retain the 500 abstract twins as the compatibility and paired-analysis arm. Use the
manifest-driven data layer and runner to adapt the **upstream hybrid task scorers**.
The older natural evaluator is a separately versioned diagnostic comparator, not
the target implementation. Report natural support from per-family/domain control
evidence; make broader semantic-validity claims only with additional validation.

This revision completes the earlier partial draft and replaces its work packages.
It corrects the assumed r16 release, automatic photoreal scorer validity, inherited
Blender coordinates, and cross-domain normalization claims. Model adapter expansion
is a follow-on; the immediate deliverable is dependable evaluation of supplied videos.

Companions: [code map](analysis/evalkit-natural-2026-10-23/code-map.md),
[data inventory](analysis/evalkit-natural-2026-10-23/data-inventory.json),
[research evidence](analysis/evalkit-natural-2026-10-23/literature.md),
[implementation brief](codex-prompt-evalkit-natural.md),
[shared literature](video-reasoning-literature-review.md).

## 1. Scope and verified starting point

### Releases and prompts

The intended source is the newer unified domain-transfer release, **not** the older
409-item Omni contract used on October 8. All source versions below are frozen inputs.

| Input | Pin or local path | Verified scope |
|---|---|---|
| EvalKit branch | `2377db486e66873d6baf7898b70a87e7198b3885` | HEAD inspected October 23; commit dated October 8 |
| Unified dataset | `xvreason/VBVR-domain-transfer@8cc7fba02ab8a61d14b1a831e2d788a3d6231d24` (`r1`) | Local `outputs/vbvr-domain-transfer/`; remote index, release and checksum manifest match local bytes |
| Blender source | `xvreason/vbvr-natural-thinkgen@29325eacf0b10b821b638e69f71246e7e140b3b9` (`prompts-r1`) | Provenance for the Blender assets/prompts |
| Canonical join | `index.csv: bench_id` | 500 unique IDs, 100 families × 5; 250 In-Domain and 250 Out-of-Domain |
| Prompt releases | Abstract `prompts-r1`; Blender `prompts-r1`; photoreal `prompts-r15` | 500 prompts each; text matches index after terminal-newline removal; abstract original also retained |

There is **no staged r16 release**. Use the exact CSV prompt text as the canonical
conditioning string; all 1,500 `prompt.txt` files add terminal newlines, so record
their file hashes separately. Prompt repair creates a separate reviewed release.
Ten prompt cells per domain contain internal newlines: use a CSV parser and preserve
them. The index uses `photoreal` for Omni;
accept `omni` as an input alias, normalize to `photoreal` in new records.

The bundle has 1,500 video paths and 1,500 first-frame paths, all present. Abstract
has 500 final-frame PNGs. Blender and photoreal have none. Blender has 500 recovered
`input.json` files; photoreal has none. There is no Pro `metadata.json` in any domain.
Paths are `<domain>/<class>/<task>/<sample>/`, whereas EvalKit expects split folders.
`class` (Pure_Reasoning / Instruction_Following), `split`, and visual `domain` are
separate axes.

Blender clips are 1024×1024, 11–228 frames (median 50), with varying native FPS;
duration median 3.5 s and range about 0.83–15.2 s. Photoreal clips are 1280×720 at
24 FPS, 96–654 frames (median 120), lasting 4–27.25 s. There are 199 photoreal clips
longer than 5 s. These are media-metadata observations, not a new full decode/hash
validation of every video; that belongs in WP1.

### Reference validity and task equivalence

The release records **27 photoreal items with open issues** across O-2 (5), O-15 (5),
G-54 (5), G-147 (1), O-36 (4), O-6 (2), and O-61 (5). Examples include additive light
mixing replacing pigment mixing, missing direction cues, and a count-only task
replacing insertion positions. A shared `bench_id` establishes lineage; it does not
prove unchanged task semantics or an accepted answer.

Keep all 500 items in the inventory and diagnostic reports. Before freezing a
semantic evaluation profile, adjudicate these issues and audit the remaining
references against their prompts. Store separate `reference_status`,
`problem_validity`, and `pair_equivalence` labels. The absence of an open issue is
not a semantic validation label. Do not silently assume that 473 items are valid.
A changed but well-defined task can be evaluated within its domain under a new
specification; it cannot enter an unchanged-task paired comparison.

Preserve overlapping Blender review flags from per-item `meta.json` as well:
84 `ambiguous_unfixed`, 39 `twin_differs`, 107 `render_issue`, 65 `kept_when_unsure`,
44 `source_false`, 25 `gt_extra_marks`, and 6 `packet_flag_doubt`. These are review
findings to adjudicate, not disjoint counts or automatic exclusions.

### Reusable implementation and its limits

`src/think_gen/natural_evalkit/` already provides `NaturalBench`, `NaturalItem`,
`evaluate(eval_info, task_specific_only=True)`, controls, diagnostics, and aggregation.
It resolves all 100 families, with specialized route and bounce evaluators and a
generic reference-relative evaluator for the others. Its criterion-weight mapping
comes from older EvalKit **`275472f`**, not the new hybrid backend.

The archived Blender v12a battery reports **83 VALIDATED / 17 WEAK / 0 BROKEN**;
there is also one unmeasurable item, G-240/00003. These verdicts concern that release
and its tested transformations. Camera controls were reported but not gating. The
battery environment was Python 3.11.14 / NumPy 2.2.6 / OpenCV 5.0.0. Later Omni runs
used a different environment and remain semantically diagnostic. Neither result
certifies the new unified photoreal release. See [Natural EvalKit](natural-evalkit.md)
and the [October 8 report](../reports/omni-evalkit-phase123-20261008.md).

The five existing natural/Omni test suites passed **106 tests** during this audit.
This establishes reuse health, not natural-domain accuracy. The local checkout
contains unrelated and relevant uncommitted work; record the exact source files
and hashes before extraction instead of treating HEAD as the whole implementation.

## 2. Upstream changes required

The branch chooses 73 Pro and 27 v1 scorers by full task name. That selection was
validated on abstract clips, not natural renders. Preserve its behavior as a named
legacy profile. [Dispatch](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_bench/evaluators/__init__.py#L268-L376),
[validation scope](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_pro_bench/VALIDATION.md).

| Code seam | Current problem | Required adaptation |
|---|---|---|
| `run_evaluation.collect_videos`, `evaluate_model` | Enumerate submitted files, so missing predictions shrink denominator; discard `details` | Manifest-first iteration, explicit statuses, retain evidence |
| `find_gt_info`; `VBVRBench.build_evaluation_info` | Split-tree paths and conventional filenames; inconsistent split discovery | One canonical resolver; optional legacy-tree export |
| `get_evaluator`, `EVAL_BACKENDS`; `evaluate.py` choices | Dispatch has no visual-domain or validity contract | Explicit domain/profile/backend selection; reject unsupported combinations |
| `BaseEvaluator.evaluate` and public entry points | Script uses task-only; library path defaults to weighted quality blend | Enforce `task_specific_only=True` in the new profiles |
| Prompt loading | Strips text; most rules ignore prompt content | Preserve exact conditioning prompt and separately version task semantics |
| Video preprocessing | v1, Pro and natural paths sample/resize differently | Preserve legacy preprocessing; version new domain preprocessing |
| Error handling | Exceptions may become numeric zero | Translate returned errors and exceptions to evaluator-error records |

Source: [runner](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/run_evaluation.py),
[library entry point](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_bench/__init__.py),
[base evaluator](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_bench/evaluators/base_evaluator.py).

A folder view solves path compatibility only. It does not change color detectors,
metric semantics, or denominator handling. `no_ssim_fallback=True` is currently
passed but not consumed; it cannot serve as a correctness guard. Pro O-36 parses
some prompt text, but replacing prompts generally does not change what gets scored.

## 3. Scoring strategy and research rationale

Use a staged combination of the following approaches. These are design choices;
none of the cited papers measures expected gains on our 500-item sets.

| Approach | Use here | Limitation / decision |
|---|---|---|
| Existing v1 / Pro / hybrid rules | Abstract compatibility baseline | Natural colors, geometry, and metadata invalidate direct reuse |
| GT-relative natural scorer | Immediate Blender and Omni diagnostics | Reference resemblance can reward an incorrect reference or reject an alternative valid solution |
| Domain state extraction + explicit task predicates | Semantic scoring target, implemented by family group | Extraction must be validated in each visual domain |
| Learned tracking / segmentation / OCR | Optional perception adapters for difficult scenes | Additional compute and uncertainty; model outputs are observations, not ground truth |
| Task-rubric VLM judge | Secondary diagnostic and adjudication aid | Requires human calibration; no automatic promotion when deterministic scoring fails |
| Metamorphic controls + independent review | Validation layer for every candidate scorer | Controls need task-specific expected labels and cannot establish everything alone |

Deterministic task rules are supported by VBVR-Pro, while NeuS-V separates temporal
specifications from video-state evidence. This motivates a small Python predicate
interface initially; a formal model checker is not required for the first release.
([VBVR-Pro, arXiv:2608.26105](https://arxiv.org/abs/2608.26105),
[NeuS-V, arXiv:2411.16718](https://arxiv.org/abs/2411.16718) — Paper Lantern discovery,
primary abstracts checked.)

Endpoint correctness and required transitions must be separate fields. VGIF-Score
provides a dependency-aware evaluation example; SemComp-Bench explicitly studies
outcome-only completion, which is appropriate only when the task specification
permits omitting intermediate steps. ([VGIF-Score, arXiv:2607.13527](https://arxiv.org/abs/2607.13527)
— Paper Lantern; [SemComp-Bench, arXiv:2608.17426](https://arxiv.org/abs/2608.17426).)

New work after the saved review cutoff reinforces separating observable physical
measurements, task execution, and visual quality. PVBench supplies object-level
physical measurements; StreamEval separately scores execution and state consistency.
Their benchmarks differ from ours, so this is supporting design evidence.
([PVBench, arXiv:2610.26711](https://arxiv.org/abs/2610.26711), October 19;
[StreamEval, arXiv:2610.28402](https://arxiv.org/abs/2610.28402), October 20.)

## 4. Architecture and contracts

### 4.1 Repository ownership

Implement the evaluation extension in a sibling checkout/fork based on the pinned
EvalKit commit, proposed path `../VBVR-EvalKit-natural`, branch `natural-eval`.
This repository owns the source dataset, prompt releases, semantic specifications,
and release-builder logic. Model-conditioning work stays in `think-gen-conditioning`.
Local preparation is independent of publishing a fork or pushing changes.

```mermaid
flowchart LR
    R["Pinned release and prompt revisions"] --> M["Canonical manifests and profiles"]
    M --> I["First frame and prompt inputs"]
    I --> P["Prediction manifest and receipts"]
    M --> E["Evaluator-only references and task specs"]
    P --> B["Versioned scoring backends"]
    E --> B
    B --> O["500-row results, evidence and coverage"]
    V["Independent validation"] --> O
```

Proposed additive layout in EvalKit:

```text
vbvr_domains/
  schema.py              # typed manifest, prediction and result records
  import_domain_transfer.py
  assets.py              # path/hash/media checks and final-frame cache
  views.py               # optional EvalKit folder export
  profiles.py            # domain, prompt, metric and eligible-ID locks
  runner.py              # expected-item iteration, resume, status accounting
  results.py             # per-item records, family aggregation and CI
  backends/legacy.py     # pinned upstream contract
  backends/natural.py    # adapter for the vendored diagnostic implementation
  backends/semantic.py   # validated perception + predicate implementations
  semantics/             # versioned family specs and domain mappings
vbvr_natural_bench/      # vendored minimal package + SYNC.md + source hashes
run_domain_evaluation.py # new entry point; old CLI remains reproducible
profiles/               # immutable release/profile locks
schemas/                # JSON schemas for interchange
contracts/              # calibration/validation records, not model inputs
tests/                  # CPU contracts, fixtures and integration checks
```

Avoid importing all of `think_gen` or its training
stack into EvalKit. Preserve upstream license/NOTICE files; reconcile Apache-2.0
license files with stale MIT packaging metadata when packaging the extension.

### 4.2 Canonical data record

Represent each item-domain-prompt combination explicitly. `paired_item_id` is the
source `bench_id`; the record ID additionally contains domain and prompt revision.
Do not infer sample IDs from an arbitrary basename or join using row order.

| Field group | Required contents |
|---|---|
| Identity | `schema_version`, `record_id`, `paired_item_id`, `family`, `task`, `sample`, `split`, `class`, `domain` |
| Source | Dataset repo + immutable revision, source index hash, relative asset paths + SHA-256, importer version |
| Conditioning | First-frame path/hash; exact `prompt_text`, `prompt_sha256`, `prompt_revision`, role `generation` |
| Reference | Reference video path/hash, optional cached final frame, width/height, rational FPS, frame count, duration |
| Semantics | `task_spec_id`, `task_spec_sha256`, `reference_status`, `problem_validity`, `pair_equivalence`, issue IDs |
| Geometry | Optional state path/hash, coordinate space, verified transform/calibration ID; nullable |
| Eligibility | Profile membership and exclusion reason, frozen independently of model results |

Only first frame and generation prompt go to a model. Reference videos, final frames,
latent solutions, and scoring rubrics are evaluator-side assets. A prompt change
invalidates generation-cache reuse even if the item ID is unchanged.

Importer defaults: abstract r1, Blender r1, photoreal r15, with abstract-original as
an explicit compatibility profile. Preserve original prompt fields as provenance.
Never silently fall back to an abstract prompt for a missing natural prompt.

Generate missing final frames from the last successfully decoded reference frame in
a derived cache, keyed by reference hash and decoder version. Do not modify the
release. Exported views contain `item.json` for our metadata; do not invent a Pro
`metadata.json`. Emit Pro metadata only after implementing and validating that task's
actual schema and coordinate mapping. Hard links may be used for immutable assets;
fall back to copy across filesystems and never edit linked source bytes.

### 4.3 Semantic specification and state extraction

A task specification records inputs, object roles, necessary initial conditions,
goal predicates, required event order, forbidden transitions, permitted variation,
and evidence requirements. Keep a prose prompt and structured specification in the
same release review, but do not parse new evaluation rules from prose on every run.

Example: a route task checks target reached, required visits in order, legal moves,
and no wall crossing. A selection task checks the selected object and permitted
marker, without imposing a route. O-15 checks the required bounce sequence only
where the problem supplies sufficient initial-motion information. Static/no-op
references need explicit treatment; frozen video is not always an incorrect answer.

`PerceptionResult` returns observations, persistent IDs, timestamps, coordinate
system, confidence/visibility, and evidence locations. `PredicateResult` returns
pass/fail/unknown per criterion with reason and evidence. Missing observations
propagate unknown; an extraction exception is an instrumentation error. A visible
rule violation is a model failure. Different valid paths/timing pass when the task
allows them. Process correctness cannot be manufactured from final-frame similarity.

Each semantic metric release declares criterion weights summing to one, mandatory
criteria, and any task-specific grading function. Default predicates map pass/fail
to 1/0; any required unknown makes the item `unmeasurable` with `score=null`.
Report the weighted graded score and a separate all-required-criteria success flag.
Do not renormalize weights around missing evidence or silently inherit proxy weights.

Blender recovered state is generally in abstract coordinates. It may supply task
semantics, but pixel masks/boxes require verified projection into the actual render.
Never attach it to photoreal frames as if it were a measured scene trace. The current
`state_path` mainly affects dynamic/static selection; it does not implement a semantic
route checker. Annotate/extract photoreal state independently and verify any mapping.

### 4.4 Profiles and backend dispatch

Domain and backend are distinct arguments. A profile locks dataset revision, prompt
revision, task-spec release, eligible IDs, scorer code/config, preprocessing, and
validation report. Reject incompatible overrides.

- `abstract-original-hybrid`: exact pinned upstream metric and preprocessing.
- `blender-r1-natural-diagnostic`: vendored natural code with explicit legacy weights.
- `photoreal-r15-natural-diagnostic`: same implementation, independently labeled
  unvalidated for semantic claims until domain evidence exists.
- **Next: `*-hybrid-natural-adapted`** (proposed, not an implemented CLI option):
  reuse the pinned hybrid-selected task formulas with versioned natural perception
  and data/metadata adapters. Record the upstream class and every adaptation.
  Keep unsupported families explicit; do not select a different scorer by model.
- Deferred `*-semantic-v1`: independent predicate research, outside the core
  adaptation. It cannot silently replace the upstream metric.

The natural adapter passes `gt_video_path`, first/final frames, `dynamic`, and
validated state metadata, then translates returned `error` fields and unmeasurable
conditions into structured results. Remove validity/denominator behavior keyed on
`domain == 'omni'`; use profile fields for every domain.

Keep upstream NumPy <2 / OpenCV <5 and historical natural scoring in separate pinned
processes/environments initially. A parent CLI exchanges JSON records and merges by
record ID. Consolidation is optional after measured parity; unit-test success alone
is insufficient. Pin Python, packages, ffmpeg, platform and image digest.

### 4.5 Predictions, failures and reproducibility

Prediction JSONL records include `record_id`, `run_id`, `seed_or_draw`, status,
video path/hash, prompt hash, first-frame hash, and generation provenance if known.
Reject duplicate keys, unexpected IDs, mismatched prompts and ambiguous multiple
candidates. A single declared attempt is the default; best-of-k is a separate metric.
Legacy directory discovery becomes an adapter into this explicit manifest.

Process **every expected record**, including absent predictions. Distinguish:
`scored`, `missing_prediction`, `generation_failed`, `refused`, `invalid_video`,
`generation_unsupported`, `scorer_unsupported`, `unmeasurable`, `evaluator_error`,
`reference_invalid`. Record `failure_stage` as generation, decoding, reference,
perception or scoring where applicable.
Report eligibility separately; excluded references stay visible in the inventory.

A successful task failure has `status=scored, score=0`. Evaluator errors and
unmeasurable results have `score=null`; do not relabel them as task failure. Resuming
requires the same data, prompt, prediction, scorer, preprocessing and environment
hashes. A cache mismatch causes recomputation or a separate run, never silent reuse.

### 4.6 Decode and geometry policy

Freeze the current natural preprocessing as a legacy diagnostic version. For new
semantic backends, retain aspect ratio and a coordinate transform; letterbox or use
native aspect with bounded resolution. Exclude padding from masks. Never quietly
crop or stretch the scene. Log decoded timestamps and first/last frame selection.

Stream sampled frames instead of decoding the complete clip before the 100-frame
cap. Benchmark memory on the longest clip. Compare bounded uniform sampling with
event-aware refinement on bounce/occlusion/short-transition controls before choosing
a semantic sampling policy. Sparse frames can miss forbidden intermediate events.
No timing alignment may reorder events. Reference-relative pace tolerance must not
turn reversal into a valid trajectory.

### 4.7 Aggregation and comparison

Always report `n_inventory`, `n_eligible`, submitted/scored counts, each failure
status, and per-family validation scope. Provide item-micro and family-macro means;
OOD is the primary transfer endpoint, with In-Domain and overall reported alongside.
For the full balanced 500-item set the two means coincide; filtered sets may differ.

`observed_mean` averages numeric scores and is diagnostic when coverage is incomplete.
For a frozen eligible set of size N, report completion-adjusted bounds: lower = sum
of observed scores / N; upper = (sum + number of unresolved evaluator outcomes) / N.
Missing/refused/failed/unsupported generation and invalid submitted video count as unsuccessful
attempts with contribution zero under this operational policy. Instrument failures,
unsupported scoring and unobservability remain unresolved. Retain all raw statuses.
If a reference is found invalid after the eligible set freezes, mark that outcome
unresolved and invalidate the semantic summary; change membership only in a new
profile release, never retroactively for one model.
Suppress a definitive semantic mean when unresolved outcomes or unvalidated family
scorers prevent its interpretation. Exclusions are fixed before scoring predictions.

Self-reference and held-first-frame scores are **anchors**, not guaranteed ceiling
and floor. A correct prediction may outscore a flawed reference; a legitimate no-op
may score highly on a frozen control. Optional `(score-held)/(self-held)` is diagnostic
only, undefined for small/nonpositive anchor gaps, and never silently clipped.
Normalization does not make different metrics or changed tasks comparable.

Compute confidence intervals by resampling families (proposed default: 2,000 draws,
fixed analysis seed), retaining their member items. For paired contrasts, use the
same resampled families and certified same-task item pairs in both arms. Keep prompt,
generation conditions and metric semantics controlled. Report intersection size and
exclusions; do not reuse the old ±0.04 band as a universal significance threshold.
When different scorers lack cross-domain calibration, present domain tables without
claiming their numeric difference measures a causal appearance effect.

## 5. Validation and release gates

Use separate engineering and scientific gates so data support can ship with honest
diagnostic scores while semantic scoring develops.

For the owner-directed upstream adaptation, extend G2 evidence with exact upstream
formula preservation, natural-domain reference/static/wrong-instance controls and
targeted failure checks. Record support and known limitations per family/domain.
The current old-natural G2 results do not establish this new adapter's behavior.
G3 remains a stronger scientific qualification claim; its human-label study is not
a dependency for implementing, smoke-testing or reporting the adapted upstream
metric with its measured scope. Never promote a control pass into universal
semantic validity or silently turn unmeasurable inputs into task failures.

| Gate | Required evidence |
|---|---|
| G0 data support | 500 exact IDs per domain; prompt/video/frame joins and hashes valid; all missing/corrupt assets explicit |
| G1 legacy compatibility | Same inputs and pinned environment preserve raw upstream per-item score/error envelopes; wrapper status translation is tested; no approximate historical headline target |
| G2 diagnostic integration | Natural implementation reproduces pinned fixture results; all records accounted for; errors/evidence retained |
| G3 semantic qualification | Validated problem/reference/spec; held-out positives and targeted failures; perception and end-to-end accuracy with human labels |
| G4 benchmark release | Frozen eligibility and scorer support; uncertainty/coverage report; reproducible artifacts; unresolved claims withheld |

G3 controls include valid alternative solutions, wrong-object/right-location cases,
correct endpoint with illegal process, identity loss, missing events, no-op cases,
and task-appropriate frozen/reversed/shuffled/truncated clips. A nuisance is positive
only when it preserves task-relevant information. Brightness shifts can erase color
answers; camera transforms can hide geometry. Inspect control validity independently
of the scorer being tested. Metamorphic testing is useful but its robot-trajectory
results are not our evaluator's accuracy estimate.
([Metamorphic Testing, arXiv:2602.22579](https://arxiv.org/abs/2602.22579) — Paper Lantern.)

Cross-appearance twins are stress tests, not automatic positive labels for a
pixel-alignment score. For same-initial-image I2V, independently accepted solutions
from that image are stronger primary positives; use certified twins separately to
test the claim of visual-domain invariance.

Start semantic pilots with selection, route, bounce, counting/state change, and
physical-attribute families. O-2/O-61 issue cases and G-240/00003 are required negative
or ambiguity fixtures, not silent omissions. Have two independent reviewers label
reference validity and a balanced set of correct, incorrect and unobservable outputs;
adjudicate disagreements and preserve timestamps/evidence. Calibration and test items
must be disjoint; do not reuse all five items for tuning and claim held-out accuracy.
New off-benchmark controls may be needed for adequate family-level evidence.

Report false-pass and false-fail rates, sensitivity, specificity, AUROC where graded
scores allow it, abstention rate and confidence intervals; correlation alone is not
a validity gate. Historical `.85` self-score and `.90` AUROC thresholds reproduce the
old battery only. New deployment thresholds and acceptable false-pass risk must be
predeclared after the calibration pilot and before testing; five clips cannot justify
precise family-level accuracy claims. A VLM judge must pass the same independent test,
with model/rubric/frame-policy versions and repeated-call variability recorded.

### 5.1 Deferred validation research — 2026-10-26

**Scope correction after owner feedback:** the study below is retained as optional
research for stronger validity/ranking claims. It does not define a replacement
metric or impose a two-reviewer/full-packet gate on the upstream adaptation.
Core work follows the executable upstream criteria and its per-task control method;
review only concrete ambiguities or suspicious measurements as needed. Preserve
honest uncertainty and fixed-inventory reporting without building the entire study
before evaluator adaptation can proceed.

The [reviewer-bias audit](analysis/evalkit-natural-2026-10-26/reviewer-bias-audit.md)
adds validation requirements within WP4, WP5 and WP7. It does not replace this
plan, change score weights, or qualify the current pilots. Implementation of these
additions is pending. Human reference votes are not inputs to current diagnostic
scores; their main influence is through future contracts, eligibility and validation.

1. **Freeze observable criteria.** Bind each supported family/domain to exact task
   instructions, allowed alternatives, applicability, measurement tolerances and
   evidence requirements before viewing confirmatory model results. Reference
   correctness and input validity remain separate. A bad reference is not grounds
   to remove a valid task when correctness can be established independently of it.
2. **Preserve independent judgments.** Train reviewers on development examples;
   freeze instructions before independent validation. Hide model identity, scorer
   output and other reviews; record exposure where blinding is imperfect. Assess
   the natural case before the abstract comparator. Keep raw labels and evidence
   after adjudication. Distinguish factual corrections, measurement disagreement,
   ambiguous rules and unobservability; do not force consensus on unresolved cases.
3. **Measure agreement without treating it as truth.** Report paired label tables,
   raw agreement, category frequencies, unobservable rates and nominal Krippendorff
   alpha, with counts and uncertainty where support permits. Separate correctness
   from applicability/observability and report sparse strata honestly. No universal
   agreement cutoff replaces independent instrument validation.
4. **Use fresh, appropriately sampled evidence.** Current pilot references and their
   transformations are development-exposed. Hold out independent source items,
   keeping paired domains and derived controls in the same partition. The browser's
   ten-item convenience quick pass is triage only. Keep a stratified probability
   audit separate from the targeted debugging queue; retain sampling probabilities
   and weights. Synthetic challenge accuracy is not real-output error prevalence.
5. **Qualify uncertainty and coverage, not just point accuracy.** Before testing,
   declare acceptable errors, independent sample sizes, confidence criteria, coverage
   and claimed family/domain/model scope. The current `.95` screen thresholds and
   descriptive Wilson intervals do not establish G3. Zero errors in five independent
   negatives permits a 45.1% one-sided 95% binomial upper error bound. Use fixed-size
   testing or a prespecified sequential rule; narrow claims when evidence is sparse.
   After model generation is separately authorized, check differential instrument
   errors and abstentions across the claimed model/checkpoint scope without tuning
   on the confirmatory comparison. A failed audit requires an unsupported verdict
   or a new scorer version and new held-out validation.
6. **Report sensitivity alongside scores.** Preserve the frozen inventory, eligibility
   and weighting. Apply each prespecified defensible label/specification profile to
   every model; shared rules must remain coherent across items. Report paired score
   ranges and any ranking reversals, retaining unresolved items in bounds. A changed
   family rule requires rescoring that scope. Keep judgment/measurement sensitivity
   distinct from family-bootstrap sampling intervals. Withhold definitive ordering
   when plausible profiles reverse it; predeclare multiplicity handling for winner
   claims. Post-test ambiguity cannot justify choosing a favorable profile.

These requirements are informed by explicit video annotation protocols
([T2VHE](https://arxiv.org/html/2406.08845v3)), evidence of generator-dependent
evaluator drift ([GenEval 2](https://arxiv.org/html/2512.16853v1)), and uncertainty
propagation under disputed labels
([arXiv:2307.02191v2](https://arxiv.org/abs/2307.02191v2) — Paper Lantern).
The linked audit distinguishes direct evidence from cross-domain inference. Neither
latent reviewer weighting nor an AI majority is adopted as a substitute for validation.

## 6. Detailed execution todos

### WP0 Freeze scope and source snapshots

- [ ] Prepare an isolated sibling checkout at the pinned EvalKit SHA; inventory any
  existing fork/branch before choosing a destination. Preserve current unrelated work.
- [ ] Record local natural evaluator source commit plus dirty-file hashes/patch;
  isolate the minimal evaluator, loader, runner and tests to vendor.
- [ ] Create `profiles/source-lock.json` with upstream, dataset, prompt and environment
  pins. Preserve licenses and add `SYNC.md` with source file hashes and sync procedure.
- [ ] Capture abstract fixtures from the unchanged pinned runner for 100 families;
  record actual per-item results, including errors, without assuming a 0.92 ceiling.
- [ ] Add CI for imports, schemas and CPU tests; upstream currently has no test suite.

Done: reviewable source lock and baseline artifacts; no data or scorer change hidden
inside repository setup. Dependency: none.

### WP1 Import the 500-item domain releases

- [ ] Implement `import_domain_transfer.py` and schemas, reading `index.csv` with a
  real CSV parser; canonicalize domain alias and retain split/class/family/task IDs.
- [ ] Build 500-record manifests for Blender r1 and photoreal r15, plus abstract r1
  and abstract-original. Reject nonexistent r16 and ambiguous revision selectors.
- [ ] Verify all source hashes from `SHA256SUMS`, prompt hashes, uniqueness, 5 items per
  family, first-frame decode and media properties. Retain issue/provenance columns.
- [ ] Decode each reference, cache missing last frames outside the release, and record
  corruption/metadata disagreements. Verify source hashes remain unchanged.
- [ ] Export optional split-tree views and a generator-facing input manifest containing
  only first-frame/prompt fields. Add view-to-predictions helper for diagnostic anchors.
- [ ] Test multiline/exact prompts, missing assets, wrong hashes, duplicate sample IDs,
  invalid paths, mismatched families/splits and deterministic export.

Done: G0, reproducible manifest hash and inventory report. Depends on WP0.

### WP2 Bridge and adapt the upstream evaluators

- [ ] **Current priority:** add natural-domain adapters for the pinned hybrid-selected
  classes. Preserve executed task formulas and thresholds; separate data/perception
  changes from metric changes. Refactor only with upstream parity fixtures. The
  existing `hybrid` adapter currently accepts abstract inputs only; simply changing
  a CLI default does not implement natural support.

- [ ] Vendor the minimal natural package and port its tests; label weights as the
  `275472f` lineage. Add legacy and natural subprocess adapters.
- [ ] Produce a family-by-family criterion/weight comparison with the current
  hybrid backend; any revised semantics receive a new metric version.
- [ ] Add `run_domain_evaluation.py` with domain/profile selection and force task-only
  mode. Keep upstream legacy behavior as a separate supported path.
- [ ] Pass exact conditioning text and validated metadata through `eval_info`; preserve
  `details`, returned errors, effective scorer identity and preprocessing version.
- [ ] Replace `domain == 'omni'` checks with explicit fixed-scope and validity fields.
  Never borrow Blender geometry for photoreal by default.
- [ ] Run identical abstract fixtures through old/new paths in the same environment;
  compare every raw score/error and test the intentional status translation. Run
  natural identity/frozen fixtures across 100 families
  in its recorded environment and document unmeasurable cases.
- [ ] Optionally investigate one common environment, accepting it only on per-item
  parity/control evidence. Do not make consolidation a prerequisite.

Done: G1 and diagnostic adapter parity, plus the declared natural-domain upstream
adapters and their per-task mapping. The earlier old-natural bridge alone is not
completion of the corrected target. Depends on WP0–WP1.

### WP3 Account for every prediction and publish diagnostic results

- [ ] Implement expected-ID iteration, strict prediction manifest validation and a
  legacy-directory importer. Test an intentionally absent prediction in both domains.
- [ ] Add status taxonomy, atomic per-item writes, resumable cache keys, partial-run
  recovery, deterministic aggregation, and input provenance checks.
- [ ] Add result schema with scores/components, evidence, versions, status counts,
  eligibility hash and diagnostic/validated scope flags.
- [ ] Implement micro/macro/split reports, completion bounds, anchors, and paired
  family bootstrap. Test unequal family sizes, all-missing, zero-anchor-gap and
  unresolved-error cases with known arithmetic.
- [ ] Produce a 500-row diagnostic result for each natural domain using references as
  predictions; load/scoring errors are explicit and never presented as model accuracy.
- [ ] Before that full run, measure peak RAM on the longest clip with one worker and
  bound concurrency from available memory; the later streaming repair is not assumed.

Done: G2; a user can evaluate a supplied prediction set and reconcile every row.
Depends on WP2. This is the first useful integration milestone.

### WP4 Freeze semantic and prompt contracts

- [ ] Map each natural item to the selected upstream class, executed criteria,
  required detections/metadata and prompt assumptions. Record mismatches explicitly;
  do not invent stricter predicates or repair released prompts inside scoring.
- [ ] Audit all family prompts against source task and first-frame information; prioritize
  the 27 recorded issue items. Record exact instructions, required cues and goal.
- [ ] Document existing upstream task contracts and domain mappings, including
  endpoint/trajectory assumptions. Preserve formulas/weights; any proposed metric
  change is separate work, not an implicit natural-domain adaptation.
- [ ] Adjudicate problem validity, reference validity and pair equivalence separately.
  Keep all 500 inventory records; freeze eligible IDs before model scoring.
- [ ] Specify Blender coordinate transforms where available and photoreal annotation
  needs. Do not manufacture Pro boxes from abstract coordinates.
- [ ] If a prompt needs repair, write a proposed edit layer and regenerate its prompt
  hashes/spec bindings; keep released r1/r15 available for reproduction.

Done: reviewable semantic contract and issue-resolution table; no assumed r16.
Depends on WP1; can run alongside WP2–WP3.

### WP5 Validate natural perception with the upstream control approach

- [ ] Run the upstream-style reference, static and next-instance controls per
  family/domain; mismatched instances are negatives only where task semantics
  justify it. Add targeted wrong-object, missing-event and detector-failure probes.
- [ ] Start with G-131 and O-15, then the remaining existing pilot families. Reuse
  proven perception helpers where they supply the upstream observations; keep the
  separate Boolean semantic predicates out of the adapted task score.
- [ ] Add bounded-memory decode and aspect-preserving geometry as a new preprocessing
  version. Measure runtime/RAM on shortest, longest and difficult event clips.
- [ ] Build family-applicable positive/negative/ambiguous controls with independent
  labels and valid alternative trajectories; retain the old battery as regression data.
- [ ] Preserve upstream scoring thresholds; document and test detector/coordinate
  adaptations separately. Use targeted visual inspection for unclear mappings and
  failures. Do not tune to target-model scores. Broader held-out human validation
  remains available for stronger claims under G3, outside core adapter completion.
- [ ] Produce per-family/domain support verdicts tied to exact release, upstream class,
  adapter and environment hashes. Preserve all 500 rows and unresolved measurements.

Done: upstream-derived natural scorers with reproduced formulas and documented
control evidence for the named supported scope. This does not automatically pass
the stronger G3 semantic qualification. Depends on WP2–WP4; extend through the
100-family inventory without claiming support for unmeasurable families.

### WP6 Connect existing generation outputs

- [ ] Export first-frame/prompt input records and ingest existing WAN/API videos with
  per-item receipts. Match records by immutable IDs and prompt hashes.
- [ ] Reuse the fingerprint/receipt pattern in `omni_evalkit_wan_smoke.py`; record model,
  checkpoint, seed/draw, hardware, decode geometry, FPS, duration and failures.
- [ ] If fresh smoke videos are needed, start with the existing WAN path on a stratified
  small subset. Use matched prompt/first-frame inputs and inspect actual outputs.
- [ ] Declare duration/aspect policy before comparison. Model limits produce explicit
  unsupported or separate capped-duration runs, never silent truncation of the task.
- [ ] Keep new model adapters, large generation campaigns and training outside the
  core integration milestone; estimate resources from the pilot before scaling.

Done: end-to-end input → prediction receipt → result works without reference leakage.
Depends on WP1–WP3; benchmark claims also depend on WP5.

### WP7 Reproducible execution and final review

- [ ] Report upstream source/formula identity, natural adapter changes, control
  evidence and coverage. Keep extended §5.1 research outside core completion.
- [ ] Package pinned CPU scoring workers; stage into a new versioned PVC directory,
  never overwrite another session's source. Keep separate per-backend environments.
- [ ] If cluster execution is used, follow namespace `svcl-self-improve`, no tolerations,
  H100-only opportunistic priority, and recorded image/package hashes. Fail on install
  errors rather than continuing with partial dependencies.
- [ ] Add CLI examples, schemas, supported-family matrix and result interpretation to
  the fork docs. Add actual runs and artifact paths to this repo's `experiments.md`.
- [ ] Review integration changes and validation artifacts; retain dataset privacy and
  keep credentials/video assets out of source commits. Publishing is a distinct step.
- [ ] Release G4 only with declared scientific scope; otherwise ship the diagnostic
  integration with its limits visible in JSON and rendered tables.

Done: reproducible evaluation release and an explicit list of remaining semantic
coverage gaps. Depends on prior packages relevant to the chosen release scope.

Dependency order: **WP0 → WP1 → WP2 → WP3**; **WP4** overlaps WP2–WP3;
**WP3 + WP4 → WP5**; **WP3 → WP6**; **WP7** closes the selected milestone.

## 7. Proposed commands and remaining decisions

These commands describe the intended interface; they do not exist yet.

```bash
python -m vbvr_domains.import_domain_transfer \
  --source /outputs/vbvr-domain-transfer --domain blender \
  --prompt-revision prompts-r1 --out /outputs/vbvr-manifests/blender-r1

python run_domain_evaluation.py \
  --profile profiles/blender-r1-natural-diagnostic.json \
  --predictions /outputs/eval/my-run/predictions.jsonl \
  --output /outputs/eval/my-run/results

python run_domain_evaluation.py \
  --profile profiles/photoreal-r15-natural-diagnostic.json \
  --predictions /outputs/eval/omni-run/predictions.jsonl \
  --output /outputs/eval/omni-run/results
```

The design defaults are settled enough to begin implementation: use the unified r1
release, existing r1/r15 prompts, manifest-first execution, separate environments,
and diagnostic natural scores. Remaining experimental decisions are which family
perception methods pass calibration, which references satisfy their task contracts,
and which event-sampling policy preserves evidence. Record these decisions as
versioned artifacts; they do not justify changing the frozen release in place.

Completion has two explicit levels: **integration complete** means all 500 items in
each natural domain can be loaded and accounted for with corresponding prompts and
reproducible diagnostic scores; **semantic benchmark complete** additionally requires
validated scoring coverage and reference/task validity for its declared eligible set.
