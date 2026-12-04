# Omni EvalKit adaptation: phases 1–3

The first adaptation freezes the 409-item Omni scope, exposes how existing natural
EvalKit components correspond to the inherited criteria, and tests transfer using a
fixed diagnostic subset. These are reference-relative baseline measurements. They
are not yet validated semantic reasoning scores for Omni. The implementation covers
the scoring contract, dataset/prediction loading, and a diagnostic baseline.

## Frozen inputs and scoring contract

The dataset is `xvreason/vbvr-natural-omni` at commit
`f88e419bd1f763c980519a41c96e182a948c5916`. The prompt revision is
`omni-reasoning-r1`, with full manifest SHA-256
`3eb75eaddbebe9b74880babc4be464825f937f4da7cb89d278fea95b1307467d`.
The inherited criterion names and weights come from the existing natural adapter's
`FAMILY_SPECS`, whose upstream EvalKit revision is `275472f`.

- `configs/omni_evalkit/contract-r1.json` records all 97 family task summaries,
  exact inherited criteria and weights, component assignments, proxy definitions,
  limitations, dataset pins, scorer source hashes, and dependency-lock hash.
- `configs/omni_evalkit/items-r1.jsonl` records all 409 authoritative revised
  prompts, their hashes, split assignments, domain edits, flags and reference
  conflict links. This file is evaluator metadata, not generation conditioning.
- `configs/omni_evalkit/subset-r1.json` fixes the initial 31-item diagnostic set
  across 17 families, including the rationale for each selection.

All 409 items remain in scope: 208 In-Domain and 201 Out-of-Domain. The 91 other
canonical items remain outside this release. The contract does not exclude flagged
items, waive scores, or modify task instructions. A family summary is a review
index; the full per-item revised prompt controls numeric inputs, instructions,
allowed operations and stopping conditions. Recorded physical adaptations do not
waive required logical stages.

The configuration describes the baseline implementation and exposes its gaps. It
does not complete a human semantic audit of every upstream criterion. Every
criterion is explicitly `unvalidated` on Omni. A production acceptance rating or a
successful Blender battery is not an Omni reasoning evaluation result.

## What the baseline measures

Of the 97 families, 89 use the generic change-field evaluator and eight use its
route extension. Several inherited criteria share a component value, so a separate
label in the criterion table does not indicate a separate executable rule.

| Component | Implemented proxy | Semantic checks still needed |
|---|---|---|
| Final state | Reference-relative arrival/departure change and template endpoints | Object identity, numeric answer, target selection, valid alternatives |
| Process | Progress-curve alignment, monotonicity and motion centroids | Event counts/order, legal actions, simultaneity, physical time and dynamics |
| Preservation | First-frame SSIM and excess final changes outside the task region | Identity and unchanged state throughout the clip |
| No extras | Final changed area outside the reference region | Exact object/mark counts and transient extra actions |

Route scoring adds reference waypoints, path-length ratio, endpoint proximity and
axis alignment. It does not independently solve the graph or accept every legal
optimal alternative. The prompt contract permits every valid solution; any
disagreement with that policy is an evaluator limitation.

The baseline retains the existing 512-by-512 resize, 100-frame sampling cap and
24-point normalized progress curves. These choices distort 1280-by-720 geometry,
can miss brief events, and do not validate prescribed elapsed seconds. Keeping
them explicit makes a later measurement change distinguishable from a dataset
loading change. Each execution must additionally pin its actual code and installed
dependency versions; the contract's lockfile hash alone does not prove that a
cluster environment matches it.

## Reference conflicts and control interpretation

The inherited review records 35 process conflicts and two output conflicts. Four
have direct criterion-name links: G-39/00002 to `objects_preserved`, O-36/00000 and
O-36/00003 to `synchronization`, and O-54/00004 to `state_matching`. These links
identify the relevant requirement; they do not assert that the current proxy can
detect the violation.

The other 33 conflicts remain `needs_adjudication`, including omitted suffix
clearing, missing numeric insertion-position output, fading versus physical
placement, and nonuniform plate rotation. Broad names such as `animation_quality`
do not establish how those requirements should receive independent credit. No
reference is forced to score one. The 61 source-ambiguity caveats have not all been
re-established on the natural scenes.

Identity controls test decoding and self-consistency, not task correctness.
Frozen, reversed, wrong-instance or still-ending controls diagnose sensitivity;
their semantic interpretation depends on the task. Noise, color, blur and
compression count as nuisances only when relevant numbers, colors and small marks
remain intact. Retiming is not automatically a nuisance for tasks prescribing
seconds, rates, countdowns or physical dynamics.

The initial subset covers sorting, shortest routes, rotation-before-translation,
stationary-object preservation, sequence selection, occlusion, wave motion,
expanding marks, refraction, legal stacking, insertion output, exact move counts,
threshold states, sequence deletion, ballistic motion and uniform rotation. An
additional G-240 case tests an absent visible reference change. Paired examples
with and without known conflicts are included where available. This purposive
subset is neither an unbiased model ranking set nor held-out semantic validation.

## Rebuilding and checking the contract

```bash
.venv/bin/python scripts/eval/omni_evalkit_contract.py
.venv/bin/python scripts/eval/omni_evalkit_contract.py --check
.venv/bin/python -m pytest tests/test_omni_evalkit_contract.py -q
```

The builder refuses changes to the pinned prompt manifest and checks that the
subset belongs to the exact 409-item inventory. Checks also retain original
criterion weights, keep conflicts visible without score overrides, and verify
that the checked-in contract matches the actual scorer files.

## Loading and prediction coverage

`NaturalBench` detects `eval_items.jsonl` and uses its exact membership. It joins
`data.jsonl` for the revised prompt, split, revision and audit flags, validates
identities and hashes, and supports `sample_id` without breaking Blender's older
`sample` spelling. Omni does not inherit Blender camera or recovered-state
measurements. The existing Blender CSV loader remains available.

The prediction runner defaults to all 409 Omni items. An explicit expected-ID
list defines a smaller test. Duplicate or unexpected predictions are errors;
missing generations contribute zero within the fixed denominator. Evaluator
errors and unmeasurable references invalidate the complete-scope mean and are
reported separately from diagnostic partial means. Reports include item- and
family-weighted means, family-clustered intervals, and coverage. Omni outputs
declare `score_use=diagnostic_only` and `semantic_validation=not_established`.

```bash
.venv/bin/python scripts/eval/natural_evalkit_run.py \
  --gt_base outputs/omni-reasoning-20261007/repo \
  --prediction_manifest /path/to/predictions.jsonl \
  --expected_ids /path/to/expected-ids.json \
  --model_name wan22-omni-smoke --output_dir /path/to/results
```

An expected-ID JSON file is a list of strings such as `["G-131/00000"]`.
A prediction JSONL row contains `item_id` and `video` or `video_path`; relative
video paths are resolved from that manifest's directory. `--verify_hashes`
additionally checks every loaded reference video.

## Baseline diagnostic runner

```bash
.venv/bin/python scripts/eval/omni_evalkit_diagnostics.py \
  --bench outputs/omni-reasoning-20261007/repo \
  --out outputs/omni-evalkit-phase123-20261008/baseline --workers 6
```

The fixed subset requests 23 controls per item, or 713 records. Controls that
cannot be constructed receive explicit `not_applicable` records, including
singleton families without a wrong-instance sibling and references without a
valid displacement plan. They never enter control means. Runtime failures,
invalid scores and incomplete control sets remain visible.

The runner retains the existing scoring/control functions and thresholds. It
pins the dataset bytes, criterion contract, scorer files, repository lockfile,
actual Python/NumPy/OpenCV/FFmpeg versions, control list and random seed. Atomic
per-item results can resume only under the same protocol fingerprint and with a
complete set of valid control records. A failed or partial item is rerun.

Artifacts include `run.json`, `items/<family>/<sample>.json`,
`battery_rows.jsonl`, `summary.json`, `REPORT.md`, and `evidence/` containing
native first/last frames, resized masks, tracks, progress curves and registration
diagnostics. The report distinguishes the inherited control-battery verdict from
semantic validation of the revised task. Reference-conflict self-scores are
listed separately.

## Kubernetes and WAN2.2 smoke

The CPU job is `k8s/natural-evalkit/job-omni-phase123.yaml`. It uses the pinned
Hub snapshot and stages its artifacts under
`/outputs/omni-evalkit-phase123-20261008/`. The staging pod requests no GPU.
The scorer environment pins NumPy 2.4.6, OpenCV 5.0.0.93, Pillow 12.2.0 and
scikit-image 0.26.0. CPU and GPU images are also pinned by digest; the actual
environment is captured in every run receipt.

The separate `job-omni-wan-smoke.yaml` (L40/L40S) and
`job-omni-wan-smoke-h100.yaml` (opportunistic H100 fallback) use the existing shared
`run_vbvr_bench.build_pipeline` WAN2.2-TI2V-5B implementation. `../think-gen`
resolves to this repository. It reads only the safe conditioning manifest and
selected first-frame PNGs. Its four examples cover a selection mark, route,
shape placement and sequence deletion: G-131/00000, G-18/00000, O-21/00000 and
O-58/00001.

This bounded generation test uses 1024x576 (an aspect-preserving reduction from
1280x720), 24 fps, 50 inference steps, seed 1 and CPU offload. Frame counts round
up to WAN's `4n+1` requirement: 121, 145, 145 and 121 frames, respectively. The
extra frame adds approximately 0.042 seconds. It is a pipeline smoke, not a full
resolution benchmark or model ranking.

DiffSynth is pinned to `a205acb1f907cf49e1065f90cde372260a06ed5a`; its source
archive is checksum-checked and extracted onto container-local storage. The
generation environment is recorded separately from the scoring environment.
Outputs are fully decoded and checked for dimensions, frame count, FPS and
SHA-256 before entering the prediction manifest. The run records the safe-input
hashes, source hashes, model-file inventory and actual package versions.

All task jobs exclude `jamming` and `amusing`. GPU scheduling is restricted to
explicit alternative hosts, with no mutation of unrelated running jobs.

After all four generations complete, `job-omni-wan-eval.yaml` verifies their
receipts and scores them with the CPU baseline environment and an explicit
four-item denominator. It saves a run receipt, full package inventory, per-video
scores and coverage in `wan-evaluation/`.

## Initial diagnostic result

The 2026-10-08 cluster baseline completed 31 items across 17 families:
709 numeric scores plus four explicitly inapplicable controls, for all 713
requested records, with zero runtime errors. Mean identity score was 0.8495 by
item. The legacy battery yielded six passing, five weak and six broken families;
none of these labels establishes semantic validity on Omni.

G-18's two reference self-scores were 0.510 and 0.466. References with known
violations in G-202/00001, O-30/00004 and O-58/00002 nevertheless scored nearly
1.0, and O-58 passed the legacy control battery. These findings keep model scores
diagnostic until measurement and task-specific semantic checks are validated.

Full measurements and evidence are under
`outputs/omni-evalkit-phase123-20261008/baseline/`. The exact contract at run start
is preserved in `cluster/baseline-contract-r1.json`; `cluster/contract-errata.json`
records four review-summary text corrections that landed after the run began.
Prompts, criteria, weights and all 12 measured source files are unchanged between
the executed baseline and the current implementation.

The four-video WAN smoke completed with zero generation errors. All four files
passed full decoding and format checks, and their downloaded copies match the
cluster checksums. The preserved cluster prediction manifest uses PVC paths;
`wan-smoke-h100/predictions-local.jsonl` uses portable relative paths for local
evaluation. See the [phase 1–3 results report](../reports/omni-evalkit-phase123-20261008.md)
for measured results, provenance and limitations.
