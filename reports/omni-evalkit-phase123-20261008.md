# Omni EvalKit phases 1–3 — 2026-10-08

The scoring contract, Omni dataset adapter, fixed-scope prediction runner and
baseline diagnostic runner are implemented. The cluster baseline completed all
31 selected items across 17 families with zero runtime errors. The transferred
scorer has substantial measurement and semantic gaps; its scores remain
diagnostic and must not be reported as reasoning accuracy.

## Implemented scope

1. **Contract:** all 409 revised prompts across 97 families, pinned to dataset
   commit `f88e419bd1f763c980519a41c96e182a948c5916`, with inherited criterion names
   and weights, executable proxy definitions and explicit limitations. All 37
   known reference conflicts stay visible; no scores or exclusions are waived.
2. **Loading and coverage:** exact Omni manifest membership, revised prompts,
   first frames, splits and hashes; explicit prediction manifests and subset IDs;
   duplicate/unexpected prediction rejection; missing predictions counted as zero
   in a fixed denominator; evaluator errors distinguished from model failures.
   The Blender CSV path remains supported.
3. **Baseline diagnostics:** unchanged scoring formulas and control thresholds,
   23 requested controls per selected item, atomic results, protocol-bound resume,
   native frames, masks, tracks and registration evidence. A separate four-video
   WAN2.2 pipeline smoke uses only revised prompts and first-frame images.

Implementation and commands: [Omni EvalKit documentation](../docs/omni-evalkit.md).
Contract and selection: [contract-r1.json](../configs/omni_evalkit/contract-r1.json),
[subset-r1.json](../configs/omni_evalkit/subset-r1.json).

## Baseline results

All **713 requested control records** are present: 709 numerical scores and four
explicitly inapplicable wrong-instance controls for singleton families O-30 and
O-85. There are no missing items, runtime errors, invalid scores or unexpected
records. The reference identity mean is **0.8495 by item**, or **0.8471 by family**.

| Control | Mean over families |
|---|---:|
| Reference identity | 0.8471 |
| 25% / 50% / 75% partial completion | 0.3512 / 0.4426 / 0.6129 |
| Final answer shown without its process | 0.7840 |
| Wrong-instance splice / wrong instance | 0.2842 / 0.3433 |
| Reversed / frozen | 0.2697 / 0.2790 |
| Camera drift / zoom / shake | 0.8219 / 0.8216 / 0.7841 |

The inherited checks report six passing families, five weak and six broken.
Broken families are G-18, G-140, G-206, G-240, O-18 and O-85. These are the
**legacy control checks**, not validated semantic classifications on Omni.

Three findings determine how to interpret future scores:

- **Self-consistency fails on natural imagery.** G-18/00000 and G-18/00003 score
  0.510 and 0.466 on their own reference videos. Some partial controls, and one
  wrong-instance control, score higher. Registration and tracking diagnostics are
  saved; the causal mechanism has not yet been isolated.
- **Reference agreement misses known task violations.** G-202/00001 (missing wave
  motion), O-30/00004 (missing numeric insertion-position output), and O-58/00002
  (omitted suffix-removal stage) self-score approximately 1.0. O-58 also passes the
  legacy control battery. Correct scoring requires independent task semantics.
- **Control applicability needs adjudication.** G-240/00003 has no required
  visible answer change. The image-based detector nevertheless marks it
  measurable, and a frozen clip is not automatically a wrong answer for this case.

The 31-item subset was deliberately chosen for diagnostic coverage. Its aggregate
does not estimate performance on all 409 items. No thresholds were tuned to these
results, and no semantic validation claim is made.

Full [baseline report](../outputs/omni-evalkit-phase123-20261008/baseline/REPORT.md),
[summary](../outputs/omni-evalkit-phase123-20261008/baseline/summary.json),
and [per-control rows](../outputs/omni-evalkit-phase123-20261008/baseline/battery_rows.jsonl)
are available locally. Per-item evidence is under the same `baseline/evidence/`
directory; the complete downloaded archive is `baseline.tar.gz`.

## WAN2.2 smoke

The smoke uses the existing ThinkGen `run_vbvr_bench.build_pipeline` loader with
WAN2.2-TI2V-5B, DiffSynth commit
`a205acb1f907cf49e1065f90cde372260a06ed5a`, seed 1, 50 steps, CFG 5, sigma shift 5,
CPU offload and tiled VAE. It generates 1024×576 at 24 fps, preserving the source
16:9 aspect ratio. This reduced-resolution run tests the pipeline, not a model
ranking. The selected IDs are G-131/00000, G-18/00000, O-21/00000 and O-58/00001.

All four videos generated successfully, with zero generation errors. Frame counts
are 121, 145, 145 and 121; rounding to WAN's `4n+1` requirement adds one frame to
each requested duration. Every output passed full decoding and frame-count,
dimensions, FPS and SHA-256 checks before prediction-manifest inclusion. The
downloaded files match those hashes.

| Item | Frames | Duration | Generation + validation | Legacy diagnostic score |
|---|---:|---:|---:|---:|
| G-131/00000 | 121 | 5.0417 s | 111.36 s | 0.2003 |
| G-18/00000 | 145 | 6.0417 s | 139.38 s | 0.6598 |
| O-21/00000 | 145 | 6.0417 s | 136.72 s | 0.2105 |
| O-58/00001 | 121 | 5.0417 s | 110.79 s | 0.3377 |

All four videos scored successfully: 100% prediction and measurement coverage,
zero missing predictions, evaluator errors or unmeasurable cases. The diagnostic
mean is **0.3521**, with `score_use=diagnostic_only` and
`semantic_validation=not_established`. This is not a reasoning-accuracy estimate.
In particular, G-18's failed destination behavior scores **0.6598**, above its
reference's self-score of **0.5103**. Its reported object-endpoint proxy is 0.9902
despite the car being absent from the destination in the final frame. This is a
concrete measurement failure to investigate before model comparisons.

Full [four-video results](../outputs/omni-evalkit-phase123-20261008/wan-evaluation/wan22_ti2v5b_h100_smoke_natural_results.json)
and [scoring receipt](../outputs/omni-evalkit-phase123-20261008/wan-evaluation/run_receipt.json)
retain the components, measurements, source hashes and scope.

Total generation and validation took 498.24 seconds after model loading. The GPU
job took 20 minutes 33 seconds including one external preemption and two startup
sequences. Generation inputs were independently checked: the safe manifest has
exactly six allowed fields, and the selected prompts and first-frame hashes match
the generation plan. No reference video, final frame or review field enters the
model call. Cached model weights are recorded by filename, size and modification
time; weight bytes were not independently hashed.

Six-frame visual spot checks show changed candidate props and several ring-like
shapes in G-131, a car that misses the destination in G-18, an unfilled LEGO gap
and added pieces in O-21, and deletion of left-side items in O-58. These are
qualitative observations, not human-adjudicated benchmark labels. See
[visual observations](../outputs/omni-evalkit-phase123-20261008/review/visual-spot-checks.json)
and the corresponding contact sheets in `review/`.

All generated videos and receipts are preserved in
`outputs/omni-evalkit-phase123-20261008/wan-smoke-h100/`.
`predictions-local.jsonl` provides relative video paths for local evaluation;
the original `predictions.jsonl` retains the cluster paths.

## Verification and provenance

- **106 tests passed**, including existing natural EvalKit tests and new loader,
  contract, coverage, diagnostics and WAN input-safety tests. Ruff, contract
  regeneration and `git diff --check` pass.
- Four actual Blender reference regressions retain approximately 1.0 identity
  scores, with lower frozen controls. This is a targeted regression check, not a
  rerun of the historical 500-item Blender battery. Results:
  [blender-regression.json](../outputs/omni-evalkit-phase123-20261008/blender-regression.json).
- Baseline: Python 3.11.16, NumPy 2.4.6, OpenCV 5.0.0, six workers on
  `exp-19-10.sdsc.optiputer.net`. All 12 baseline source hashes match the local
  implementation. Package inventory, image digest and Kubernetes receipts are in
  `outputs/omni-evalkit-phase123-20261008/cluster/`.
- Four explanatory family summaries were corrected as the baseline started.
  The original contract is preserved with its exact run hash
  `9fbfe74f77bc328f8ba3040f671264028673f99f70e5ac7ef002812aa6448b3b`;
  the current contract hash is
  `674040cb48f5500cd3a3f6629f2cbc19f8954ae28a13140d4a109e90f2deb9c9`.
  [Contract errata](../outputs/omni-evalkit-phase123-20261008/cluster/contract-errata.json)
  records the exact text-only differences. Prompts, criteria, weights and formulas
  are identical. Resume of the original baseline requires its preserved contract.
- The H100 job was externally preempted once on `exp-19-11` before any clip
  completed, then restarted on `exp-19-09`. Logs and events are retained. Both jobs
  explicitly exclude jamming and amusing; no unrelated workloads were modified.
- A floating CPU image tag resolved to Python 3.11.17 on the first scoring node,
  versus 3.11.16 in the baseline. That attempt was stopped and archived separately
  as `wan-evaluation-unpinned/`. The final scoring job uses the baseline's exact
  image digest and Python 3.11.16. CPU and GPU manifests now pin the measured image
  digests. Numerical package versions and overlapping evaluator source hashes
  match between the baseline and final scoring jobs.

Next work is measurement repair and semantic validation using separately
adjudicated examples. Phases 1–3 provide the auditable baseline for that work;
they do not implement or validate the later semantic scorers.
