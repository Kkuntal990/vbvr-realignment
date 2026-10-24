# Natural EvalKit integration verification — 2026-10-23

**Diagnostic integration; no semantic benchmark or model ranking claim.**

Subsequent work is recorded in [the native semantic pilot continuation](semantic-pilots/results.md):
five video extractors, 181 passing tests, 150 control/reference attempts, blinded
human review packets and explicit remaining support/G3 gaps. The results below
remain the earlier diagnostic snapshot. The later
[checkpoint investigation](checkpoint-forensics.md) recovered factor dimension 32
but not the original training configuration.
Four 500-record manifests passed complete reference decoding. All 2,000 natural
self/frozen result rows retain the fixed inventory, including unmeasurable cases.
No release edit, model generation, push or upload was performed.

| Domain/control | Numeric / 500 | Unresolved | Observed diagnostic mean | Operational bounds | Wall seconds |
|---|---:|---:|---:|---|---:|
| blender-self | 499 | 1 | 0.996434 | [0.994441, 0.996441] | 546.5 |
| blender-frozen | 499 | 1 | 0.233282 | [0.232816, 0.234816] | 630.1 |
| photoreal-self | 496 | 4 | 0.892885 | [0.885742, 0.893742] | 1135.0 |
| photoreal-frozen | 496 | 4 | 0.254615 | [0.252578, 0.260578] | 966.6 |

These are reference-self and held-first-frame controls. Numeric self-scores do
not establish that a reference obeys its prompt. Frozen controls need not be
semantic failures for null-action tasks. The official semantic mean stays null.
Wall times reflect local scheduling and are not GPU-generation throughput.

Abstract compatibility: **100/100 exact** raw score/error/details
comparisons against unchanged upstream, original prompt, one item per family.
The recorded NumPy 1.26.4 / OpenCV 4.11.0.86 environment lacks OCR/torch;
this is adapter parity, not a full historical environment or accuracy claim.

Natural blender self fixture parity: **500/500 exact** raw envelopes against the earlier pinned local run.
Natural photoreal self fixture parity: **500/500 exact** raw envelopes against the earlier pinned local run.

The natural environment remains separate: Python 3.12.3, NumPy 2.4.6,
OpenCV-headless 5.0.0.93. All eleven vendored natural Python files match the
recorded source snapshot, and all upstream scorer Python sources are unchanged.
The full source archive and per-file hashes are preserved beside the runs.

## Evaluator smoke and packaging checks

CPU suite: **126 passed, 1 skipped**; lint passed. The skipped test needs
an older private snapshot; current-release full controls above were run separately.
The unpacked source bundle passed a fresh CLI smoke in each natural domain:
five reference-self submissions covering the pilot groups, one intentionally
corrupt control, one declared synthetic failure, and 493 absent submissions.
Each smoke retains all 500 rows. All ten numeric results exactly match the full
self runs; corrupt/failed/absent submissions contribute explicit operational zeros.
These are evaluator fixtures, not generated model outputs or model performance.

Local package commit: `a80f12e240817677b12b3942052ed92cdf98e575`; archive SHA-256:
`7ae20e5c72df4befea7fbc2ee6ec0e2a493ad643491fac1436bfae047b77ec96`. Separate CPU environment locks are included;
dependencies are not bundled and no container/PVC upload was performed.
The run-source archive preserves the exact source used for the 2,000 controls.
Final packaging adds formatting and a calibration-abstention fix in unused pilot
utilities; the diagnostic backend, runner and all vendored scorers are unchanged.

## Work-package disposition

| Package | Result and remaining gate |
|---|---|
| WP0 | Source snapshots, separate environment locks, CPU CI and 100-family baseline recorded. |
| WP1 | Four exact-prompt manifests; all 1,500 unique reference videos fully decoded, all source checksums passed; derived final frames stay outside the release. |
| WP2 | Isolated task-only adapters, full raw evidence and all-family criterion/source comparison; exact abstract and natural self parity recorded above. |
| WP3 | Fixed denominators, explicit failures, atomic/resumable receipts, micro/macro/split summaries, bounds and paired family bootstrap; 500 self rows per natural domain. |
| WP4 | 1,000 hash-bound semantic annotation records and complete prompt decision sheet. Owner adjudication and domain-native mappings remain pending. |
| WP5 | Bounded decoder, five executable predicate pilots and full-domain self/frozen controls. Independent perception/human-label tests are missing; **no family passes G3**. |
| WP6 | Safe generation inputs, prediction ingestion and campaign receipt schema. Old four-clip TI2V-5B run fails current prompt identity; no current checkpoint outputs exist. |
| WP7 | Local source/environment packaging, docs and test evidence. PVC staging/publishing requires approval; **G4 is not released**. |

## Decisions and artifacts

- [Prompt decision sheet](prompt-review/owner-decisions.md): 46 edit candidates, 27 staging issues, 40 owner calls; all 81 unfinished proposals second-checked.
- [Semantic contract candidates](semantic-contracts-candidate.json): diagnostic inventory retained; semantic eligibility false until adjudication.
- [Checkpoint proposal](model-evaluation-proposal.md): owner selected 14 available configurations, two revised 50K cells pending; ten-clip/six-GPU-hour model smoke deferred until the evaluator adaptation/smoke gate and later training-config investigation. The owner does not know the configs' location.
- [Machine-readable verification](integration-verification.json) and [per-family control table](control-family-summary.csv).
- Private artifacts: `outputs/evalkit-natural-20261023/session-20261023/`; earlier imports: `outputs/evalkit-natural-adaptation-20261023/manifests/`.
- Evaluator implementation: sibling `../VBVR-EvalKit-natural`, branch `natural-eval-integration-20261023`; task documentation remains in this repository.

## Reproduction

Use the sibling guide `docs/natural-eval.md`. Import with `--decode-media` and
`--final-frame-cache` outside the release. Run `vbvr_domains.preflight` before
selecting concurrency. Build controls with `vbvr_domains.controls --kind self|frozen`
and score using `run_domain_evaluation.py --backend natural --workers 4` in the
recorded environment. The initial Blender self run used two workers. Run
`scripts/check_legacy_parity.py --backend hybrid --workers 4` in the legacy
environment against the pinned upstream checkout. No command generates model outputs.
Regenerate this report with `python3 scripts/eval/summarize_domain_integration.py`.
