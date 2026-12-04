# Omni domain-transfer method ranking — 11 September 2026

**Natural reference image + abstract video ranks first across its available family coverage.** Rendered-video-only ranks first when all methods are restricted to the original five shared families. Composited natural drafts preserve initial state, final state and trajectory most strongly on average, but retain more diagram-like appearance. No method is an established universal winner.

All **180 saved original Omni generations and two local corrected derivatives** were reviewed. The main ranking uses **176 full-sequence originals**; four short G-12 probes and two derivatives are separate. There are 12 families, with **one original ground-truth instance per family**. All seeds, retries and prompt revisions were retained. Forty-seven requests without saved output are inventoried but cannot receive a video score.

## Ranking across available family coverage

The table includes methods tested on at least three families. Different coverage prevents interpreting these scores as a controlled comparison. Index values are not percentages of correctness.

| Rank | Method | Index /100 | Videos | Families | D | I | F | T | C |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Natural reference image + abstract video | 31.43 | 125 | 12 | 3.62 | 3.64 | 3.35 | 3.21 | 3.44 |
| 2 | Rendered video only (C0) | 28.75 | 5 | 5 | 3.40 | 3.60 | 3.00 | 2.80 | 3.60 |
| 3 | Abstract reference image + abstract video | 27.26 | 14 | 6 | 3.19 | 3.39 | 3.11 | 3.00 | 3.83 |
| 4 | Composited natural video + Omni polish | 26.67 | 9 | 5 | 2.87 | 4.00 | 3.87 | 3.73 | 3.53 |
| 5 | Natural reference image + rendered video (C) | 18.75 | 5 | 5 | 3.40 | 3.60 | 2.80 | 2.60 | 3.40 |

D = natural-domain appearance; I = initial state; F = actual final state; T = ordered trajectory/state progression; C = visual coherence. Each dimension is rated 1–5. The index is **100 × (D−1)/4 × (min(I,F,T,C)−1)/4**. Thus a video rated 4 on every dimension scores 56.25. Weak motion, endpoint or coherence limits the reward for appearance.

Aggregate seeds/retries within exact generation configuration, then configurations within family, then families equally. No best seed is selected. The pipeline ranking includes all recorded prompt recipes, so an older poor recipe also contributes.

## Comparison on the same five source tasks

For G-12, O-15, O-17, O-18 and O-39, the order is:

| Rank | Method | Index /100 |
|---:|---|---:|
| 1 | Rendered video only (C0) | 28.75 |
| 2 | Composited natural video + Omni polish | 26.67 |
| 3 | Natural reference image + abstract video | 25.00 |
| 4 | Abstract reference image + abstract video | 23.33 |
| 5 | Natural reference image + rendered video (C) | 18.75 |

This ordering change is consequential: the overall lead of natural-image-plus-abstract-video partly reflects its additional source families. The rendered-video-only result has just five videos, with uneven performance across tasks. Composited video has the strongest mean preservation scores in this comparison (I 4.00, F 3.87, T 3.73), but lower domain appearance (2.87).

## Recipes and narrower experiments

- **Creative full-scene natural reference + abstract video:** 34.38, 30 videos across five families. It is a useful starting recipe for broader natural staging, with failures on domino propagation and camera orbit.
- **Context-rich natural reference + abstract video (v2):** 33.44, 30 videos across five families. Its domain score is 3.96, but initial/trajectory scores are 3.36/3.08. Convincing scenery often survives better than task structure.
- **Second-pass natural selector replacement:** 49.22, nine videos, four configurations, **G-22 only**. Seven retain ratings ≥4 on every dimension. This is the highest narrow-family result, not evidence of general superiority. The evaluation permits a natural selector to replace the green outline by role; requiring identical selector class/color would need a different contract.
- **Video plus endpoint references:** 16.41, five videos over two families. The available trials do not show that endpoint conditioning preserves the intervening motion.
- **Natural reference + rendered video (C):** 18.75, versus 28.75 for rendered video alone (C0) on the same five families. Adding that reference image did not improve this small archived comparison.

Exact configurations repeated under different run labels are collapsed for aggregation. For example, Robot Home V10 reuses the original Robot Home configuration; its label is not treated as a new independent method. Equivalent configurations in the two-seed runs are similarly attributed to their earliest recorded recipe.

## Which task families remain problematic

Counts below are full-sequence original generations only. “All five ≥4” identifies review candidates, **not certified passes**.

| Family | Task | Videos | All five ≥4 |
|---|---|---:|---:|
| G-12 | Robot/reward collection | 22 | 0 |
| G-21 | Descending occluder | 15 | 7 |
| G-22 | Moving selector | 17 | 11 |
| O-15 | Bouncing object | 12 | 0 |
| O-17 | Color merging | 19 | 1 |
| O-18 | Refraction | 7 | 3 |
| O-24 | Interrupted domino chain | 20 | 0 |
| O-32 | Curved object track | 8 | 3 |
| O-39 | Maze route | 10 | 1 |
| O-45 | Fixed-position token reveal | 10 | 8 |
| O-55 | Rigid-object camera orbit | 18 | 0 |
| O-62 | Initial rise and vertical fall | 18 | 2 |

The main defects are robot scale changes, displaced rewards and altered collection routes; incorrect domino counts/propagation; orbit requests becoming object rotation in a fixed room; and wrong or duplicated numerical scale labels in otherwise convincing falling-object scenes. Some curved-track outputs retain route topology but substantially enlarge or shift the trajectory.

## Representative videos with ground truth

These illustrate strengths and failure modes. They are not the samples used to compute a best-of ranking; every video contributes to the tables above.

| Example | Generated video | Ground truth | Comparison frames | Index |
|---|---|---|---|---:|
| Smart windows selector | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-creative-variants-20260909/videos/G-22/smart_home_windows/202/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-five-families-two-seeds/inputs/G-22/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-51551b6b5451/evidence/aligned-reference.png) | 56.25 |
| Second-pass natural selector | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-natural-selector-v1/videos/G-22/museum_tiles/202/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-five-families-two-seeds/inputs/G-22/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-39bb90a23246/evidence/aligned-reference.png) | 56.25 |
| Descending warehouse screen | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v2/videos/G-21/warehouse_door/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v1/inputs/G-21/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-0071e628eee2/evidence/aligned-reference.png) | 56.25 |
| Space-station curved track | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-creative-variants-20260909/videos/O-32/space_station/505/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-five-families-two-seeds/inputs/O-32/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-987b053f7f6e/evidence/aligned-reference.png) | 56.25 |
| Desk token reveal | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v2/videos/O-45/puzzle_card/attempt-02/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v1/inputs/O-45/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-2d58582c65cb/evidence/aligned-reference.png) | 56.25 |
| Outdoor drop tower | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/505/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v1/inputs/O-62/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-7081b3f53b36/evidence/aligned-reference.png) | 56.25 |
| Robot: scale and pickup defects | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-10/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/natural-omni/abstract/G-12/00/abstract/ground_truth.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-bb4457a5ed51/evidence/aligned-reference.png) | 18.75 |
| Dominoes: count/state defects | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-creative-variants-20260909/videos/O-24/kitchen_chocolate/202/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v1/inputs/O-24/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-5b35a30f5228/evidence/aligned-reference.png) | 18.75 |
| Sculpture: object rotates, camera stays fixed | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v2/videos/O-55/stone_sculpture/attempt-01/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-new-families-v1/inputs/O-55/source.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-e424e1258c9c/evidence/aligned-reference.png) | 18.75 |
| Composited maze: faithful, more diagram-like | [Watch](/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/outputs/natural-omni-groundtruth/polished/O-39/attempt-02/raw.mp4) | [Source](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/natural-omni/abstract/O-39/00/abstract/ground_truth.mp4) | [Frames](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/items/omni-9ec475170699/evidence/aligned-reference.png) | 37.50 |

## Evidence, corrections and limits

Every video passed full decoding: **19,656 frames, 823.67 seconds**. Each received two separate Gemini 3.1 Pro Preview calls: candidate-only appearance/entity observation, then original-reference comparison. Generation prompts, method labels and previous verdicts were withheld. Playback-speed and hold differences were allowed; route order, extent, object relationships, task-relevant colors and actual ending remained constraints.

**44 assistant visual spot audits produced score corrections on 25 videos.** Raw model/numeric scores remain untouched. The raw number of full-sequence videos with all five ratings ≥4 was 48; the audited count is **36/176**. The broad method ordering remained the same, while the leading method’s index fell from 34.46 to 31.43. This is not independent human validation, and uninspected clips may still contain judge errors.

Supplementary unique-color tracking was attempted on 43 G-22/O-32/O-62 videos and yielded 15 measurements under its stated assumptions. The rest are unresolved, not failures. For example, the small space-station track has an ordered polyline discrepancy of approximately 0.0334 scene widths; enlarged museum/space-station variants are approximately 0.128/0.146. Missing terminal objects in O-62 are handled as expected absence, not invented coordinates. Camera/view registration and object identity remain limits; interpolation does not certify continuity.

These ratings are a comparative archive assessment. They do not replace the earlier acceptance gates or establish a release pass rate. Family coverage is unequal, generation model versions differ, and there is only one source instance per family. Close ranks should guide the next controlled experiment rather than be treated as statistically established differences.

Implementation and validation: the source/configuration/media hashes were verified, the exact evaluated source snapshot is retained, all **48 repository tests** pass, and lint passes. There are no unresolved API errors or unscorable outputs.

## Full artifacts

- [All audited per-video scores and video paths (CSV)](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/audited-results.csv)
- [Complete pipeline/recipe tables and audit explanations](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/audited-report.md)
- [Machine-readable audited summary](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/audited-summary.json)
- [Raw model/numeric results](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/results.json)
- [Audit decisions and evidence](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/assistant-audits.json)
- [Validation and environment provenance](/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/analysis/omni-method-ranking-20260911-final/validation.json)
- [Evaluation protocol](omni-method-ranking-protocol.md)
- [Earlier literature-grounded acceptance criteria](generated-video-acceptance-criteria.md)
