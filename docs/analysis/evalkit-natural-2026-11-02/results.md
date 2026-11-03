# First upstream natural-domain adapter results

Date: **2026-11-02**. Implemented and tested G-131 selection and O-15 bounce in
the actual upstream hybrid scoring path. The target remains **1,000 natural
reference videos: 500 Blender and 500 photoreal**, representing the same 100 task
families × five items per domain. Another 500 abstract twins are the compatibility
arm. Different release snapshots and derived control videos do not add benchmark
items. This milestone covers **20 natural references in two families**; 98
families still need adapters.

Evaluator implementation: sibling `VBVR-EvalKit-natural`, branch
`natural-eval-integration-20261023`, commit
`18d0e31163f73a1e34fca21c576f337b5849d640`. No model generation was launched.

## Measured results

Each cell shows the mean of numeric scores and the number measurable out of five.
These are development controls, **not model accuracy**. Missing measurements are
retained as nulls, not converted into successes or averaged as zero.

| Domain / task | Reference self-check | Frozen first frame | Next instance from family |
|---|---:|---:|---:|
| Blender / selection G-131 | 1.000 (5/5) | 0.000 (5/5) | 0.180 (5/5) |
| Photoreal / selection G-131 | 0.951 (5/5) | 0.000 (5/5) | 0.000 (5/5) |
| Blender / bounce O-15 | 1.000 (4/5) | 0.342 (4/5) | 0.565 (2/5) |
| Photoreal / bounce O-15 | 0.865 (4/5) | 0.314 (4/5) | 0.352 (2/5) |

All ten selection references yield a score, and all ten frozen selection controls
score zero. The next-instance control deliberately submits another item's video
under the current item's conditioning identity; it tests mismatch sensitivity,
not a guaranteed wrong answer. In Blender, two of these selection controls retain
partial credit (0.432 and 0.467). None of these results establish performance on
generated model outputs or on unseen scenes.

There are 60 control attempts: 50 numeric and ten unmeasurable. Each of six runs
preserves all 500 inventory rows, totaling 3,000 rows, including 2,940 explicit
`scorer_unsupported` entries. The final worker source/runtime fingerprint is
identical in all six runs. These repetitions are accounting rows, not 3,000
distinct benchmark videos.

Exact numbers, per-item components, missing-frame indices and run fingerprints:
[results.json](results.json). Compact table: [control-summary.csv](control-summary.csv).
Raw logs, full trajectories, predictions, media and worker receipts:
`outputs/evalkit-natural-upstream-20261102/controls-v2/`.

## What was adapted

The implementation follows the owner's
[upstream alignment direction](../evalkit-natural-2026-10-26/upstream-alignment.md).
It adds a `hybrid-natural` backend and inherits the actual video-mode methods from
upstream `2377db486e66873d6baf7898b70a87e7198b3885`:

- G-131: `match_score * (0.6 + 0.4 * consistency_score)`.
- O-15: `0.40 * max(physics, trajectory_coverage) + 0.60 * trajectory`, with
  upstream ball-count and foreground penalties unchanged. Logged penalties that
  upstream does not apply remain unapplied.

Only perception, native observation metadata and data access are adapted. Two
small upstream hooks allow selection-processor construction and circle detection
to be overridden; their default behavior remains unchanged. The old `natural`
diagnostic scorer and separate Boolean semantic pilots were not substituted for
the upstream task calculations.

G-131 uses native candidate boxes and the reference's visible marker. It does not
import earlier proposed target answers, human votes, or semantic qualification
flags. Persistent initially red objects are suppressed for detection. Circles
overlapping no candidate by more than the upstream ignored-overlap threshold
(0.25) are discarded before nearest-candidate reference target assignment. The
same rule considers every candidate and applies to reference and prediction.

This fixes a concrete development failure: photoreal wood/brick texture produced
extra circle detections and invented additional reference targets. The initial
version's five photoreal reference scores were 0.278, 0.235, 0.487, 0.996 and
0.301. The final version yields 0.858, 0.982, 0.972, 0.996 and 0.946, with one
reference target each. Upstream scene-consistency penalties remain; scores were
not normalized to make references equal one. The development runs are preserved
in `controls-v1/` and earlier probe JSONs. These references informed the fix, so
this is development evidence rather than held-out validation.

O-15 tracks native ball-color components inside a native table quadrilateral,
maps positions into a declared 1024-square table plane and supplies those
observations to unchanged upstream calculations. It requires at least 90%
unambiguous track observations and records missing/ambiguous frames. Existing
annotations were reused only after matching first-frame, video and prompt hashes.
They describe image regions and are explicitly marked as AI observations.

## Remaining failures and interpretation

- Blender O-15/00003 recovers only 43 of 50 observations, with missing indices
  17 and 44–49. The final ball is near the back cushion. It remains unmeasurable;
  the coverage threshold was not lowered to obtain a score.
- Photoreal O-15/00000 recovers only 69 of 144 observations. Its detector misses
  substantial near-edge/terminal motion, so it remains unmeasurable.
- Photoreal O-15/00001, 00003 and 00004 detect an extra static dark component as
  well as the moving ball. Upstream's two-ball penalty makes their self-score
  0.82. The remaining measurable photoreal self case scores 1.0. Ball detection
  and native table regions need refinement before these measurements are trusted.
- The Blender renderer specifies a square table; the estimated corners still
  have measurement error. Photoreal's square metric aspect ratio is an unverified
  assumption. Its image quadrilateral alone cannot establish reflection angles
  in physical coordinates. Photoreal bounce physics remains diagnostic.
- Frozen bounce videos receive partial credit under the inherited scoring
  calculation. This behavior is reported rather than removed by changing weights.
  Small selected-control means must not be promoted to an overall natural score.

The selection smoke checks support continued adaptation. Bounce requires further
perception work. Neither family is labeled broadly semantically validated, and
these results do not demonstrate that human/annotation bias has been eliminated.
They reduce reliance on subjective score labels by using explicit observations,
fixed upstream calculations, and reproducible controls. A broad human review
study is not a blocker for this implementation work.

## Data and verification

Both imports use the separate local `outputs/vbvr-domain-transfer-blender-r2`
snapshot. Blender has 500 items under `blender-closure-r2`; photoreal retains 500
items under `prompts-r15`. The original release is untouched. The importer now
accepts this r2 release through explicit index/release/checksum pins and does not
misattribute it to the original Hugging Face commit. Each import verified its
selected assets against checksums, probed media and derived final frames outside
the source. A full decode of all 1,000 videos was not repeated in this session.
The separate Blender repair audit is recorded in
[the closure report](../blender-closure-2026-10-26.md).

Verification completed:

- **100/100 exact abstract comparisons** against the pinned upstream checkout,
  one original-prompt identity fixture per family, in the same environment. The
  harness explicitly records the two modified upstream files. This checks default
  compatibility, not OCR functionality, semantic accuracy or every abstract item.
- **190 tests passed, one skipped**, using Python 3.12.3, NumPy 1.26.4 and
  OpenCV 4.11.0. Regressions cover inherited task methods, retained penalties,
  selection/static/wrong-target behavior, warm backgrounds and irrelevant rings,
  missing tracks, stale source bindings, invalid videos and repaired-release IDs.
- Ruff checks on the changed adapter/test/harness modules and whitespace checks
  pass. All six final controls match the current worker source/runtime receipt.

Runtime packages, complete logs and a source archive are in
`outputs/evalkit-natural-upstream-20261102/`. Research context was reused from the
shared literature review. A targeted Paper Lantern geometry query returned no
matching evidence; its response is saved as `paper-lantern-geometry.json`. No new
paper or performance claim was inferred from that response.

## Next implementation work

1. Fix O-15 edge tracking and static-component counting with observation overlays;
   add controls that distinguish extra balls from fixed scene objects. Establish
   photoreal plane geometry before making physical-angle claims.
2. Adapt the next planned families O-31, O-39 and O-58 using their actual hybrid
   evaluator selection and native observations. Retain all unresolved rows.
3. Extend shared perception to the remaining family groups, with reference,
   frozen and task-specific failure controls for each domain. Separate reference
   development from validation on new generated predictions.
4. After evaluator readiness, resume the approved scope of 14 available Wan/LTX
   configurations, leave the two missing revised-50K configurations pending, and
   resolve generation provenance and budget before large model evaluation.

Runnable commands and profile contracts are in sibling
`VBVR-EvalKit-natural/docs/upstream-natural-adapters.md`. No push or upload occurred.
