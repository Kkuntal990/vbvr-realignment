# Evaluating the pilot-real natural test set with VBVR-EvalKit

Prepared 2026-09-22 in worktree `/Users/kuntalkokate/svcl-projects/vbvr-blender-domain-eval`,
branch `blender-domain-eval`. Supersedes the renderer-specific half of
[`blender-domain-eval-plan.md`](blender-domain-eval-plan.md) (2026-09-16), whose analysis of
EvalKit itself still stands and is not repeated here. What changed is the renderer: the set
to be scored is now produced by `scripts/pilot_real/` on `main`, not by the bench500 real-v2
route, and it emits different artifacts.

Everything in "What the videos actually give the evaluator" was measured today against the
`pilot-real-full-r1` renders. The numbers are recorded in
[`outputs/analysis/pilot-real-eval-evidence.json`](../outputs/analysis/pilot-real-eval-evidence.json)
and reproduced by the four scripts in `scripts/eval/`.

## What the videos actually give the evaluator

**Geometry inverts exactly. This is the good news, and it is verified.**
The renderer authors its camera, so `render.json` carries `camera.matrix_world`, `lens_mm`,
`sensor_width_mm`, the world scale `world_units_per_px`, and `object_heights` per element.
Projecting the renderer's own play rectangle through that camera reproduces its framing rule
(`span` fills `fill` of the sensor) to **ratio 0.99** on every design where `fill` is known
exactly. So a pixel can be mapped to the abstract task plane analytically — no estimation, no
registration against ground truth. `scripts/eval/measure_projection.py` is the check.

Two residuals that are *not* camera error and must be designed around:

- **Anchor convention.** Projecting an element's centre and comparing it with the centroid of
  its rendered colour disagrees by a median 83 px at 1024², and the disagreement scales with
  object height: flat items land within a pixel (G-217 0.7 px, G-247 0.8 px, G-219 4.3 px)
  while tall ones do not (G-138 165 px, G-221 242 px). A visible body centroid is not a planar
  point. The evaluator must anchor on the observed **ground contact**, using the known object
  height, exactly as item 6 of the 2026-09-16 plan requires.
- **Naive colour blob matching is not a detector.** Sweeping the assumed anchor height does not
  close the gap (best-fit fraction 1.30, still 58 px), which means the matcher is selecting
  wrong regions in a dressed scene. That is a detector problem, not a geometry problem.

**Colour identity does not survive the render. This is the blocking finding.**
77 of the 100 evaluators key on hard-coded colour values. Measured on the new renders:

| measurement | result |
|---|---|
| element disc matching its recovered RGB (ΔE < 60) | median **0%**, mean 11% |
| same colour sampled at a random location (control) | mean 6% |
| hue error vs the recovered source hue, chromatic elements | median **84°** |
| elements within 20° of source hue | 41% |
| saturation, source → rendered | 195/255 → **46/255** |
| value, source → rendered | 249/255 → 144/255 |

An element's own colour is barely more present at its predicted location than at a random one.
Every absolute colour threshold in the evaluator suite is therefore invalid on this corpus, and
it fails **silently** — a correct video scores near zero rather than erroring.

**This is inherent to natural imagery, not a defect to fix in the renderer.** Comparing whole
clips:

| set | mean saturation of chromatic pixels | chromatic area |
|---|---|---|
| abstract VBVR ground truth | **214/255** | 5.8% |
| design previews (the owner-approved reference) | 92.9 | 30.5% |
| pilot-real natural renders | 101.7 | 35.7% |
| selected-renders (the rejected pass) | 98.8 | 32.8% |

The abstract source is flat saturated colour on a blank field; natural scenes carry six times
the chromatic area at half the saturation. **The owner-approved reference shows the same
profile as our renders** — our set is in fact marginally more saturated. So "make the colours
survive" cannot be satisfied by making the videos look less natural without reversing the
owner's decision of 2026-09-21. The adaptation has to happen in the evaluator, with one
bounded exception (§2).

## Design

The 2026-09-16 plan's architecture is retained in full: two explicit modes (`legacy`,
`blender`) with `UNSUPPORTED` rather than silent fallback; a vendored, hash-pinned EvalKit
under `third_party/`; the `SceneSpec` / `ReferenceTruth` / `VideoObservations` split with
reference truth reaching only the scoring stage; a replaceable observation backend; explicit
`OK / UNSUPPORTED / UNMEASURABLE / INVALID_INPUT / ERROR` reporting; and published
denominators. Only the parts the new renderer changes are restated.

**1. Rectify first, score unchanged.** Each frame is warped by the inverse of the recorded
camera to the canonical top-down 1024² plane at a stated height, then the stock task method
runs on that raster. Criteria, weights and thresholds stay frozen. Rectification is per
element-height, not per frame: planar marks rectify at z=0, a solid at its contact plane.

**2. Two renderer contract changes, both small and both necessary.**
   - `render.json` must record the full canvas→world transform (`units_per_px` **and** the
     canvas centre). Today only the scale is written and the centre has to be re-derived by
     re-running the renderer's own calibration, which is fragile and already cost an hour of
     false leads in this analysis.
   - The scene must carry a **colour reference chart** outside the play area: a small strip of
     the exact RGBs the sample's elements use, on the same material path and lighting. That
     turns an unknown per-scene colour transform into a measured one. It does not change how
     the scene looks to a viewer and it does not touch the play area. This is the bounded
     exception to "adapt the evaluator, not the renderer".

**3. Colour becomes relative and calibrated, never absolute.** The perception layer solves the
scene's colour transform from the chart, maps each evaluator's hard-coded target through it,
and matches in a hue-and-ordering space with per-scene tolerances rather than fixed ΔE. Where
a task's answer is "the blue one" among several, prefer **relative ordering** of the calibrated
hues over any absolute band. Families whose answer depends on a colour distinction that
survives neither calibration nor ordering are marked `UNSUPPORTED` for that domain — metadata
cannot restore what the pixels do not carry.

**4. Identity comes from geometry and tracking, not colour.** Element association uses the
rectified footprint, the conditioning frame (a supplied input), and motion continuity. Colour
is one cue among several and never the primary key. The 15 whole-frame pixel-diff families
remain individually treated; they break under any restaging and are not rescued here.

## Testing that the evaluator is actually correct

A correct reference render scoring well proves only that the pipeline runs. The question is
whether the evaluator *discriminates*, and that is answered only by controls. The 2026-09-01
lesson is the precedent: a gate read 7/10 on photographic plates while rejecting both true
positives, because the control battery had never been run and an all-ones mask matched every
pixel. **No score from this evaluator is quotable until the battery below passes.**

**Positive controls — is a correct video recognised?**
- The natural reference render itself, scored through the same candidate path as a model output.
- A second correct render of the same state with different permitted nuisance: different HDRI,
  lighting power, material roughness, and asset choices within the same kit. Both must score in the
  same band; a large gap means the evaluator is keying on nuisance.
- The abstract source clip through the legacy path, to confirm the scoring rules themselves are
  unchanged (`1e-8` parity against the repaired baseline on all 500 originals).

**Negative controls — is an incorrect video rejected?** Generated by re-rendering from *mutated
recovered state*, so the wrong video is identical to the right one in every respect except the
answer. This is the part the renderer makes cheap and it is why the controls are trustworthy:

| control | mutation | expected |
|---|---|---|
| wrong endpoint | translate the answer element's final position by 1, 2, 4 element-widths | score falls monotonically with displacement |
| wrong selection | mark a distractor instead of the answer | near-floor |
| wrong count | delete one answer element; add one extra | near-floor, and the count component specifically |
| wrong order | swap two elements in an ordering task | falls for ordering families, unchanged for selection families |
| wrong colour | swap two elements' recovered colours | falls **only if** the family's answer is colour-dependent |
| frozen clip | hold frame 0 for the whole clip | falls for temporal families; **documented blind spot** for the 65 endpoint-only families |
| reversed / truncated | reverse frame order; cut the last 25% | as above |
| identity swap | exchange two elements' tracks | falls for tracking families |
| displaced mark | move the annotation ring off its target by 1–3 radii | falls with displacement |
| nuisance-only | change HDRI/lighting/materials, answer unchanged | **must not** fall — this is the false-positive test |

Each mutation ships at two severities (subtle and gross) so the response can be checked for
monotonicity rather than a single threshold crossing. A family whose score does not move under
its own gross negative is **broken for that family**, regardless of what it scores on the
positive; that verdict is recorded per family, not averaged away.

**Separation metric.** For each family report the measured ceiling (correct render) and floor
(gross negative) and the gap between them. A family with a gap under the abstract benchmark's
own per-family noise band cannot support a claim. Report the counts, not a single mean.

**Information-boundary checks.** Mutate private reference truth while holding the public scene
and the candidate fixed: observation caches must be byte-identical. Deny the perception stage
the renderer's auxiliary passes and confirm scores are unchanged. Displace an element far
outside its expected path and confirm the detector still finds it — a detector that only looks
where the answer should be will pass every negative control for the wrong reason.

## Build order

| Stage | Deliverable | Done when |
|---|---|---|
| 0 | Renderer contract: record canvas centre; add the colour chart | A rectified frame round-trips without re-deriving calibration; chart pixels recoverable |
| 1 | Vendored EvalKit + legacy parity harness | `1e-8` parity on 500 originals against the repaired baseline |
| 2 | `rectify.py` + anchor model + observation cache | Contact-anchored positions within each task's own decision margin |
| 3 | Colour calibration from the chart | Calibrated hue error and the share of families whose thresholds become usable, both reported |
| 4 | Control generator (`mutate_state.py`) + battery | Every mutation renders; ceiling/floor/gap table per pilot family |
| 5 | Five-family pilot adapters (G-3, O-15, O-22, G-206, G-158) | Positive and negative controls pass, blind spots documented |
| 6 | Coverage expansion | Every family/domain validated or explicitly `UNSUPPORTED`, with denominators published |

Stages 0–4 do not depend on the remaining renders and can start immediately. Stage 4 is the
gate: no natural-domain score is reported before its battery passes, and the battery's own
result — including families where the evaluator cannot discriminate — is part of the
deliverable rather than a hurdle to clear quietly.
