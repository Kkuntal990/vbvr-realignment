**Blender domain transfer evaluation — analysis and implementation plan**

Prepared 2026-09-16. Status: planning complete; evaluator changes have not started.
Worktree: `/Users/kuntalkokate/svcl-projects/vbvr-blender-domain-eval`.
Branch: `blender-domain-eval`, created from `main` at `057f606`.
The worktree has its own files and outputs directory; it does not link its outputs
or environment to the rendering worktree. Git history is shared, as with any worktree.

The objective is to evaluate the stronger Blender domain transfers and, subsequently,
model-generated continuations of those scenes. Adapt how EvalKit observes objects,
marks, and motion while preserving each task's implemented scoring rules and weights.
A correct reference render is necessary for calibration; it is not proof that the
evaluator can distinguish a correct candidate from an incorrect one.

**What the analysis established**

- This repository owns generation and cluster orchestration. EvalKit itself currently
  lives outside it, staged at `/outputs/tools/VBVR-EvalKit`. Both the fetched
  [upstream revision](https://github.com/Video-Reason/VBVR-EvalKit/tree/275472ffe5ccf76f3a41fb55379ce170397c0c12)
  and the staged checkout report SHA `275472ffe5ccf76f3a41fb55379ce170397c0c12`.
  The staged source adds a missing `safe_distance` import in
  `vbvr_bench/evaluators/Out_of_Domain_50_part1.py`; the other 15 compared Python
  files are byte-identical. Pinning the upstream SHA alone would lose this repair.
- A fresh run of the existing AST audit against both sources resolves all 100
  evaluators and matches 100 task directories / 500 samples in the local bench mirror.
  On the reachable scoring path, 77 families have hard-coded colour values,
  12 use grayscale, 10 compare colours relatively, and one has no colour dependence.
  Fifteen families perform whole-frame pixel comparisons. These are static audit
  findings, not measured failure rates on the new videos.
- The candidate-frame access classes are 42 first-and-final, 23 final-only,
  19 sampled, and 16 all-frames. Here “all” means all frames supplied to the task
  method: the default loader caps videos at 100 evenly sampled frames. Temporal
  sampling must be recorded and preserved for score compatibility.
- `run_evaluation.py` discovers only the existing split/task/`00000.mp4` layout,
  whereas Blender produces family/sample/domain/`video.mp4`. It averages discovered
  files, so missing candidates can silently change the denominator. Both the base
  evaluator and runner can turn exceptions into zero scores. The new route needs
  an expected-item manifest and explicit measurement status.
- `task_specific_only=True` selects the task score, but the base implementation still
  computes the other dimensions first. An optional task-only fast path should bypass
  those computations after regression checks; otherwise irrelevant image-quality
  failures can prevent task scoring.
- The active renderer is already moving to `docs/real-v2/SPEC.md` in the sibling
  `vbvr-bench500-blender` worktree: actual object descriptors, environments,
  physical scale, procedural/imported objects, and contrast carriers. Its five pilot
  families are **O-15, G-3, G-158, G-206, O-22**, with two domains each. Earlier plans
  limited to flat shapes, unchanged outlines, or a small natural subset are insufficient.
- Existing renderer contracts include `bench500-state/v1`, card/plan v1 and v2,
  `render.json`, `idpass.npz`, and v2 `geometry.npz`. Camera metadata includes
  intrinsics/extrinsics and `state_uv_to_pixel_homography`. Geometry adds footprints,
  projected bounding volumes, depths, and shadows. These are useful reference
  annotations; model-generated candidates do not have their own Blender passes.

The [100-family audit snapshot](analysis/blender-domain-eval-audit.json) records the
source hashes, local repair, renderer contract hashes, task mappings, scoring weights,
and current adapter status. Renderer changes are uncommitted and active in another
worktree; recheck the recorded interfaces before implementing. Full audit reports and
read-only source copies are in this worktree's ignored `outputs/analysis/` and
`outputs/reference/` directories. No video-scoring experiment was run for this plan.

**Implementation design**

1. **Keep two explicit evaluation modes.** `legacy` uses the repaired baseline and its
   existing behaviour. `blender` uses a validated domain adapter for each family.
   An unsupported family has `UNSUPPORTED`, never an automatic legacy fallback.
   Preserve the mathematical task formulas, weights, decision thresholds, early exits,
   and reference dependencies. The actual code is authoritative: for example O-15's
   “physics” component measures final-position distance, despite its docstring
   describing reflection laws. Improving that rule would require a separate metric version.

2. **Pin a self-contained EvalKit baseline.** During implementation, vendor the small
   source tree into `third_party/VBVR-EvalKit/`, including its Apache license and a
   provenance file with the upstream SHA, file hashes, and reviewed `safe_distance`
   repair. Keep domain interfaces in `vbvr_bench/domains/` and make small explicit
   changes at the evaluator/base/registry seams. This gives the branch a reviewable
   implementation without depending on a mutable shared PVC checkout or another
   worktree. Do not merge the renderer branch to obtain its entire working tree.

3. **Define a versioned transfer manifest.** One row identifies
   `(split, task_dir, family, sample, domain_key, render_revision)`, with the original
   sample identity, natural conditioning frame/prompt, natural reference clip,
   candidate clip, native dimensions/fps/frame count, and all source hashes.
   Include references to state, plan, camera, object descriptors, ID/geometry passes,
   construction verdict, and the frozen selection decision. Separate render revision
   from domain identity so rerenders cannot silently reuse results. Resolve full task
   directory names through the verified registry, never family-name guessing.
   Support both all-domain diagnostics and one preselected domain per sample.
   Domain selection must be frozen before inspecting a model's scores.

4. **Separate reference information from candidate observations.** Use three typed
   inputs: `SceneSpec` (public task, conditioning frame, initial object identities,
   appearance vocabulary, and camera calibration), `ReferenceTruth` (private expected
   states/answers), and `VideoObservations` (measurements from candidate RGB frames).
   Only the scoring stage receives `ReferenceTruth`. The detector must not read future
   GT positions, expected counts, final masks, answer locations, or candidate ID passes.
   Renderer passes can validate the detector on held-out reference RGB clips, and
   frame-zero masks can seed an I2V tracker because that frame is a supplied input.
   Objects appearing later require detection from the candidate, across the scene.
   Static content must be re-observed; copying reference walls would hide wall deletion.

5. **Introduce a replaceable observation backend.** Cache per-frame instance masks,
   identity associations, anchor/centroid, visible contour, colour measurements,
   mark/text observations, confidence, and explicit absence/occlusion/ambiguity.
   Start with deterministic foreground/contour/mark detectors for the pilot and a
   pinned open-weight segmentation/tracking backend where textured objects require it.
   Choose and freeze that backend using the pilot detection validation, not a model's
   reasoning score. Object recognition alone will not cover thin rings, numeric labels,
   or new answer marks; those require separate extractors. Retain unmatched objects
   and unexpected appearances so count errors and hallucinations remain measurable.
   Associate identity using observed appearance, motion, and public initial conditions,
   never proximity to the expected answer trajectory.

6. **Express observations in the original task coordinates.** Invert the recorded
   camera mapping for planar objects/marks and preserve pixel-centre conventions.
   For tall objects and side views, estimate an observed base/contact anchor or pose
   using the known object model and camera; a visible body centroid is not a planar
   point. Reference time-varying geometry cannot supply candidate motion.
   Map pixel-distance/area tolerances into the canonical abstract coordinate system,
   retaining the original numeric thresholds. Do not register a candidate to its GT
   trajectory, stretch away a geometry mistake, or resample time to force agreement.
   Preserve original frame indices and timestamps in the observation cache.

7. **Adapt perception at each task's existing boundary.** Extract detector calls into
   an interface whose legacy implementation calls the original helper. The domain
   implementation returns the same measured primitives in canonical coordinates.
   Refactor inline detections only where necessary, with differential tests of the
   old and refactored legacy path. For tasks with pixel-level operations, an optional
   canonical label raster may be built from observed masks; every scored dynamic
   attribute must come from those observations. Such a raster is accepted only after
   proving it preserves the task's measured quantities. Fifteen whole-frame comparison
   families need individual treatment, not a global background subtraction switch.
   If shape, colour, or overlap defines the task, the transfer must retain that property
   visibly or the family/domain pair is unsupported; metadata cannot restore it.

8. **Cache and report measurements explicitly.** Cache keys cover video content,
   scene-spec and manifest hashes, detector code/weights/configuration, calibration,
   decode/frame-sampling policy, and environment versions. Reference truth is excluded
   from the observation key/input and included in the score key. Scoring is a pure
   CPU operation on validated observations. Report `OK`, `UNSUPPORTED`,
   `UNMEASURABLE`, `INVALID_INPUT`, or `ERROR`; non-OK records have a null score and
   a reason. A confidently observed wrong answer or missing object is a valid low
   task score, not a detector abstention. Never interpolate an invisible answer as
   though it had been observed.

**Build order and concrete deliverables**

| Stage | Files and changes | Completion condition |
|---|---|---|
| 1. Baseline and inventory | `third_party/VBVR-EvalKit/`; `scripts/eval/audit_evalkit.py` adapted from the existing audited utility; `configs/eval/blender_families.json`; baseline regression fixtures | Exact repaired source is reproducible; all 100 families have an explicit adapter status; baseline scores/errors are captured before refactoring. |
| 2. Data contract and bridge | `src/think_gen/domain_eval/{manifest,reference,export}.py`; `scripts/eval/prepare_blender_eval.py` | Read v1/v2 artifacts without importing or mutating the renderer; reject stale/probe/partial/reference-invalid inputs; export a natural bench tree with real first/final frames and a checked manifest. |
| 3. Perception and coordinates | EvalKit `vbvr_bench/domains/{schema,perception,geometry,cache}.py`; diagnostic overlays | Measured candidate observations remain independent of private GT; transformations and camera/anchor cases pass geometry and corruption controls. |
| 4. Five-family pilot | Explicit adapter registry; helper seams in the five relevant evaluator parts; `tests/test_blender_eval_pilot.py` | All five pilot families have candidate-derived observations, preserved formulas, per-component outputs, and validated positive/negative controls. |
| 5. Reproducible runner | `scripts/eval/run_blender_eval.py`; `src/think_gen/domain_eval/{report,calibration}.py`; dedicated perception/scoring job templates | One manifest-driven end-to-end pilot run, cached CPU re-score, stable provenance, correct expected counts and no silent skipped/error samples. |
| 6. Coverage expansion | Additional per-family adapters and fixtures, grouped by required observations | Every family/domain is either validated or explicitly unsupported; a full 500-sample result is emitted only when its frozen cohort is completely scored. |

The pilot follows the actual renderer cards:

| Family | Initial domains | Required measurements | Deliberate wrong-answer control |
|---|---|---|---|
| O-15 | Billiards, air hockey | Ball trajectory and endpoint in task coordinates; reference trajectory; existing bounce/smoothness calculations | Remove a bounce, change endpoint, or freeze the ball. |
| G-3 | Cookies on tray, craft foam | Shape/type, size, colour, identity, and final row positions | Swap size order or move a piece out of the row. |
| G-158 | Workshop pucks/rings, kitchen rings | Hollow versus filled interiors and observed answer-ring coverage | Circle a filled object, omit a hollow one, or add extra rings. |
| G-206 | Craft polygons, sign blanks | Observed polygon edges and target/mark geometry | Circle a non-pentagon or change the marked object's edge count. |
| O-22 | Wooden blocks, stage cases | Source/target panel boundaries, observed block states, preserved target, sampled motion | Alter the target, put a wrong block in the result, or show no movement. |

Use sample `00000` in both domains for engineering, then the remaining four original
samples per family as held-out validation: **10 development + 40 held-out natural
reference videos**, once the renderer supplies them. Record source prompt differences;
changing a domain's language must preserve the instruction and not disclose its answer.
The current cards and local first-frame assets establish the pilot scope, not that all
50 completed renders are already available.

After the pilot, expand by extractor reuse: endpoint/selection/counting tasks,
multi-object ordering and tracking, grids/graphs/mazes, marks/lines/overlap,
physics trajectories, then specialised text/symbol/colour/whole-frame tasks.
The audit's frame classes estimate observation demand, not adapter difficulty.

**Validation and reporting requirements**

- **Legacy parity:** on the same pinned environment, compare the repaired baseline
  with the refactored legacy path on all 500 original references and one existing
  500-video model-output run. Require identical task scores, components where
  exposed, sample inclusion, and error behaviour (numerical comparison tolerance
  at most `1e-8`). Keep fixture-level parity checks for each changed helper.
- **Positive controls:** evaluate accepted natural reference RGB through the same
  candidate detector as model outputs. Also use a second correct render of the same
  state with different permitted lighting/material/asset nuisance choices. Compare
  detected identity, contour, anchor, colour and events with held-out renderer passes.
  Report detector accuracy and task scores separately; GT self-score need not be 1.0.
- **Negative controls:** use matched, task-specific wrong answers from the same
  initial scene, with at least one subtle and one gross error per scored component
  where meaningful. Also exercise frozen/reversed/truncated clips, object deletion,
  extra objects, identity swaps, displaced marks, and wrong colours when colour is
  task-relevant. A final-only evaluator may legitimately ignore a temporal corruption;
  record that blind spot instead of silently adding a new temporal penalty.
- **Information-boundary checks:** alter private future GT/answer metadata while
  holding the public scene and candidate fixed; observation caches must be unchanged.
  Compare candidate scoring with reference auxiliary passes available versus denied
  to the perception process. Shift an object far outside its expected path to ensure
  the detector still sees it. Validate static-wall deletion and extra-object controls.
- **Input and resume checks:** reject duplicate/unknown IDs, cross-domain reference
  mismatches, hash mismatches, invalid codecs, stale caches, malformed observations,
  and incomplete reference artifacts. Count every expected candidate, including
  missing/truncated ones. Do not silently truncate observations, pad missing frames,
  reuse a prior render's output, or count completion markers as completed samples.
- **Release targets (proposed, not measured):** legacy parity passes; every deterministic
  severe wrong-answer control reduces its intended component or reveals a documented
  inherited blind spot; at least 95% measurable coverage over the held-out pilot;
  zero silent errors or omissions. Freeze perception thresholds on development data.
  Report coverage counts and uncertainty at this small sample size. Require coordinate
  errors to stay below the affected task's decision margin, rather than one universal
  mask-IoU bar. Human adjudication of borderline and sampled accepted cases is required
  before claiming validated benchmark transfer.
- **Denominators:** publish expected/scored/unsupported/unmeasurable/invalid/error counts
  per family, domain, split and overall. A partial run reports `mean_score_on_scored`
  and `[sum(valid_scores)/N, (sum(valid_scores)+N-n_valid)/N]` bounds over its fixed
  cohort. Emit a complete-cohort `mean_score` only when all expected rows have valid
  scores. Domain failures therefore cannot improve a headline by disappearing.
- **Comparison:** retain raw task scores; report per-domain correct-render ceilings
  and task-specific wrong-answer floors separately. Optional anchored scores require
  a validated non-degenerate ceiling-floor gap, an explicit formula and version, and
  separate naming. Compare matched original items on the same fixed coverage set;
  use family-clustered intervals. Domain variants are repeated measurements, not
  additional independent benchmark items. Do not label the adapted natural metric
  as an official leaderboard-comparable result.

**Execution boundary and remaining dependencies**

The existing `run_vbvr_bench.py --gt-base` can consume an exported natural bench tree
for generation. Give each variant a separate output root. Keep the existing launcher
as the legacy route and add a dedicated manifest-driven launcher for Blender scoring;
its completion condition is the expected candidate list, not `.done.shard*` counts.
Pin dependencies and model weights, verify hashes, fail dependency installation on
error, and separate optional GPU perception from CPU scoring. Stage source, tools,
caches and results under a new `/outputs/blender-domain-eval/<revision>/` root.
The existing shared `/outputs/tools/VBVR-EvalKit` must remain an immutable reference
for this work. No cluster jobs were launched or shared sources changed during planning.

Implementation can begin with the baseline, schemas, geometry fixtures and legacy
regression independently of rendering. End-to-end validation depends on a frozen
v2 artifact snapshot, complete reference renders with natural prompts/conditioning
frames, renderer correctness evidence, and matched negative controls. The detector's
weights/runtime choice must be resolved by measured pilot performance. Full coverage
also requires explicit decisions for transfers that replace a task-defining shape,
colour or symbol with something that no longer visibly encodes the same problem.
These are tracked dependencies, not reasons to loosen scoring criteria.
