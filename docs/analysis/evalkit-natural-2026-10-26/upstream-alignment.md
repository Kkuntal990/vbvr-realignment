# Upstream EvalKit alignment — owner correction, 2026-10-26

**The target is a natural-domain adaptation of `merge-pro-eval`, preserving its
task-specific scoring behavior.** Building a separate semantic scoring system and
making a large human-label study the next prerequisite expanded the task beyond
that goal. This correction takes precedence over the earlier bias-study work items
and semantic-pilot recommendations. WP0–WP7 remain the plan of record.

The remote branch was verified with authenticated `git ls-remote` on October 26:
`2377db486e66873d6baf7898b70a87e7198b3885`, matching our existing source snapshot.
Anonymous browser/API requests failed; the Git remote supplied the verification.
See [alignment-verification.json](alignment-verification.json) for the source check.

## What upstream does

The [hybrid dispatch](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_bench/evaluators/__init__.py)
selects Pro scorers for 73 tasks and legacy scorers for 27. This is not an all-Pro
backend. Each selected evaluator computes its task-specific score from detected
observations, reference assets and, where supported, metadata. We retain task-only
mode and its component/details output.

The [upstream validation record](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_pro_bench/VALIDATION.md)
compares reference-as-prediction, static frames and next-instance references on five
instances per task to choose the hybrid mapping. It explicitly notes that mismatched
instances are not true negatives for every task. Reproduce that control structure
on natural inputs, add specific failure probes where necessary, and record scope.
Its abstract-domain support list is the starting mapping, not evidence that all
73 Pro detectors already work on photoreal videos.

## Where our implementation diverged

- The existing `vbvr_domains/backends/legacy.py` calls the actual upstream classes
  but rejects non-abstract domains. It is an abstract compatibility adapter.
- `backends/natural.py` calls `vbvr_natural_bench`, an older `275472f`-lineage
  reference-relative metric. Its current scores are historical diagnostics, not
  adapted `merge-pro-eval` scores.
- `semantic_pilot.py`, `predicates.py` and the five native extractors form a separate
  experimental path. Useful detection work may be reused, but its Boolean task
  judgments are not the upstream scoring formulas.
- Importing, hashes, media checks, manifests, receipts, fixed-inventory accounting,
  subprocess isolation and abstract parity are reusable. They do not need rebuilding.

The existing full mapping is
`../VBVR-EvalKit-natural/profiles/criterion-comparison.json` (100 tasks). It already
shows non-equivalence. Use it to locate the upstream classes; **do not infer the
executed formula from `TASK_WEIGHTS` or a class docstring alone.**

## Concrete scoring behavior to preserve

These are video-mode calculations in the pinned code; helper thresholds and
subcalculations remain part of the metric.

| Family | Hybrid choice | Executed scoring behavior | Natural adaptation focus |
|---|---|---|---|
| G-131 | Pro `SelectFigureEvaluator` | `match_score * (0.6 + 0.4 * consistency_score)`, with preceding overlap/ambiguity/consistency penalties | Object masks, selection marks, reference target mapping and scene-change measurements |
| O-15 | Pro `BallBounceEvaluator` | `0.40 * max(physics, traj_coverage) + 0.60 * trajectory`, foreground deduction, clipping | Ball tracking, boundary geometry, reference trajectory and foreground measurements |
| O-31 | Pro `BallEatingEvaluator` | 50% final state + 50% eating process | Object identity, disappearance/occlusion, contact and size observations |
| O-39 | Pro `MazePathfindingEvaluator` | Mean of proximity, coverage and continuity factor, multiplied by `(0.4 + 0.6 * wall_multiplier)` | Grid/wall/start/goal/path extraction and reference-coordinate mapping |
| O-58 | Legacy `SymbolDeleteEvaluator` | 40% deletion + 30% reorganization + 20% order + 10% fidelity | Symbol/object detection, layout, color/identity and area measurements |

Two important source-reading findings: G-131 declares 0.2/0.8 weights but its active
method uses the formula above; O-39's docstring describes a product but its return
uses the mean-based formula above. Preserve executable behavior with parity tests.
Do not “correct” those discrepancies during domain adaptation. Likewise, O-15
records some penalty diagnostics that its returned formula does not apply.

Upstream assumptions can conflict with a natural prompt or scene. For example,
O-39 uses an optimal-path cell set when its grid extraction succeeds. Report such
contract differences; do not silently substitute a different route predicate and
call it the same metric. A required observation with no defensible natural mapping
is an unsupported measurement, not grounds to fabricate metadata.

## Corrected implementation sequence

1. **WP2/WP4:** bind every family to its actual upstream class and required inputs.
   Extract or override perception/data-access helpers where practical. If perception
   and scoring are intertwined, make the smallest refactor and establish parity
   before changing natural perception. Keep criteria, weights and score thresholds.
2. **WP5:** start with G-131 selection and O-15 bounce. Run unchanged abstract
   fixtures, then natural reference/static/next-instance controls and targeted
   counterexamples. Compare component evidence and record unsupported observations.
   Extend this same process through the remaining task inventory.
3. **WP3/WP7:** retain 500-row accounting, exact prompt/input identities, runtime
   receipts and a family/domain support report. Identify every result as upstream
   abstract, adapted upstream natural, or historical natural diagnostic.

The natural adapter itself is still missing. Changing `--backend natural` to
`--backend hybrid` today would reject the natural inputs; removing that check would
not adapt abstract-image detectors. No CLI option is advertised as implemented
until the adapter and its smoke evidence exist.

## Human review and scientific claims

Humans can inspect ambiguous references, unclear metadata mappings and suspicious
control results. They do not assign or reweight the automatic model score. Completing
both 50-item packets, estimating annotator reliability or building a new label-study
pipeline is **not a prerequisite for core adaptation and smoke testing**.

Keep the previous bias research as optional evidence for stronger semantic-validity
or ranking claims. A control-tested upstream-derived metric remains a specific
automatic metric with limitations; using the same method does not prove perfect
domain invariance. Preserve uncertainty where measurement fails and do not convert
previous null semantic scores into qualified scores by relabeling them.

This correction changes the plan and handoff, not scorer code or historical results.
The semantic-pilot work is retained for possible reuse, with further expansion
deferred. Existing release decisions and separate model-generation authorizations
are unaffected.
