# Omni method ranking — evaluation protocol, 2026-09-11

The current question is **how much natural-domain quality each method achieves while
preserving the ground-truth initial state, terminal state and trajectory**. This is stricter
than the previous acceptance pilot, which allowed alternative valid paths.

## Cohort and provenance

The archive contains 180 saved original Omni generations and two locally corrected derivatives,
across 12 families. It includes every completed seed, retry and prompt revision; no seven-day
window or best-of selection is applied. Forty-seven saved Omni requests have no completed
video and are recorded separately as requests without saved outputs, not assigned visual scores. Gallery,
delivery, source, guide and comparison copies are not additional generations. Veo videos are
outside this Omni-only comparison. The scanner also checked the other local natural-domain
output roots for additional Omni request sidecars.

Four originals are short G-12 diagnostics: two three-second motion probes and two first-leg
endpoint probes. They are evaluated against their documented diagnostic references and
reported separately from full-sequence methods. Locally corrected derivatives are also separate.
The nine natural-selector edits are second-pass Omni generations: their evaluation reference
is the original abstract G-22 source, not the earlier generated video used as edit input.

Input-media hashes, model versions, configuration, method recipe, source hashes and gallery
crosswalk are frozen per output. Methods have unequal source coverage and prompts evolved;
this is an observational archive comparison, not a controlled causal experiment.

## Evidence and scores

Every video is fully decoded. A candidate-only call receives the opening/actual last images
and full video, inventories entities, describes events and rates domain quality and coherence.
A separate call receives the original reference and candidate, their endpoint images, a
normalized-time inspection sheet and the independent endpoint inventory. Generation prompts,
method identity and previous verdicts are hidden from the judges. Video input requests sampling
at native FPS, capped at 30. A sampled visual judge does not certify frame-exact tracking.

Both calls use the same pinned model and rubric throughout the run. The saved prompts define
ordinal scores from 1 to 5; 0 means unobservable and yields no combined score.

| Dimension | High score | Low score |
|---|---|---|
| Domain | Convincing real-world staging, appropriate natural counterparts, coherent materials and lighting | Abstract diagram or superficial texture skin |
| Initial | Same entities, counts, attributes, sizes, positions and scene structure | Changed starting problem or large geometric differences |
| Final | Same answer-bearing objects, count, colors, position and relationships at the actual ending | Wrong, partial or missing outcome |
| Trajectory | Same ordered route, turns, intermediate states, events and extent | Shortcuts, wrong bounce/event sequence, teleportation or unrelated motion |
| Coherence | Stable readable objects and scene, continuous interpretable movement | Severe morphing, duplication, scale changes, disappearance or cuts |

Default timing policy allows overall playback-speed changes and different opening/ending
holds, while preserving the route and event order. A different legal maze/collection route
does not count as the same trajectory. `--timing original` additionally requires the original
clock. Stationary tasks are compared by their state/reveal sequence; camera-orbit tasks by
viewpoint progression and rigidity, not merely object-center movement.

Existing local color/angle/position instruments are applied where supported. A numeric final
state FAIL caps final fidelity at 2/5; an ambiguous measurement is recorded without pretending
it is a failure or a verified pass. Visual trajectory ratings remain qualitative, not pixel
RMSE or calibrated cell tracking. All results are provisional and `release_certified=false`.

## Ranking rule

Let D, I, F, T and C denote the five 1–5 scores. The **transfer index** is

`100 × (D−1)/4 × (min(I,F,T,C)−1)/4`.

This prevents excellent appearance from compensating for a poor trajectory or endpoint.
It is an explicit operating index, not a percentage of correctness or a literature-certified
metric. Separate dimension means and counts with all five dimensions ≥4 accompany every rank.
Missing observations are omitted from the mean with their coverage explicitly reported;
they are never silently scored as zero or replaced by a successful seed.

Aggregation proceeds in three steps: average seeds/retries sharing the exact generation
configuration (excluding seed), average configurations within each family, then average families.
Both pipeline-level and recipe-level rankings are provided. Pairwise comparisons use only
overlapping families. Single-family methods and partially observed comparisons cannot establish
a general winner over methods tested on a broader set. Differences may reflect source difficulty,
prompt/reference design, model version and generation budget as well as the pipeline itself.

The previous 72-video acceptance labels are not reused as strict trajectory scores. The earlier
false PASS and disputed missing-wall failure motivate endpoint inventories, actual reference
images, explicit locations for geometric claims, and spot auditing of ranking leaders.

## Reproduce

```bash
PYTHONPATH=src caffeinate -i .venv/bin/python -m think_gen.omni_ranking \
  --output outputs/analysis/omni-method-ranking-20260911-final \
  --workers 8 --api-attempts 3 --timing aligned
```

Successful requests resume from exact content-addressed caches; retries retain their lifetime
attempt counts. Media are sent through the project's existing Google Interactions API using
the existing credential, with `store:false`; no video generations are requested. The run
retains its code snapshot, settings, per-video judgments, raw responses, sampled evidence,
CSV and family/configuration-balanced tables. No claim of independent human calibration is made.

## Post-run audit and supplementary measurements

The primary run's implementation and prompts remain frozen. A separate local postprocessor
applies disclosed assistant visual-audit corrections to a derived copy, retaining the raw
scores, numeric vetoes, evidence and explanations. Audits check candidate hashes and link to
source/candidate comparison sheets. This is not a second independent human rating panel, and
uncorrected clips have not thereby been certified. Exact configurations that appear under
different run labels are attributed to their earliest recipe label for recipe-level summaries.

The supplementary tracker measures unique green outlines in G-22 and unique red objects in
O-32/O-62. It rejects ambiguous components and unverified scene crops. It preserves the native
source aspect ratio, reports positions in scene-width units, and uses ordered Fréchet-style
curve comparison to allow holds without accepting reversed or extra traversals. A densified
polyline comparison reduces frame-spacing artifacts; maximum frame steps remain available
because interpolation cannot prove continuity through a jump. O-62 ends with the object absent,
so its visible prefix and terminal detection agreement are reported without inventing a final
coordinate. These instruments do not automatically modify the primary ranking.

```bash
.venv/bin/python scripts/eval/measure_omni_trajectories.py \
  --run outputs/analysis/omni-method-ranking-20260911-final
PYTHONPATH=src .venv/bin/python scripts/eval/finalize_omni_method_ranking.py \
  --run outputs/analysis/omni-method-ranking-20260911-final
```

`audited-report.md` and `audited-results.csv` contain the derived ranking; `results.json`
remains the primary model/numeric output. The finalizer refuses incomplete inventories or
unresolved evaluation errors. The separate dimension scores and matched-family tables should
be read alongside the operating index.
