# Video acceptance pilot — 2026-09-10 (Pacific)

Applied protocol **video-acceptance-v2.1** to the frozen 72-video Omni gallery: **1 provisional PASS, 55 FAIL, 16 REVIEW**.

All **9,208 frames** decoded successfully (388.33 seconds of footage). Complete image-inventory, quality, and reference reviews: **72/72**. Unresolved API/measurement errors: **0**.

These are automated pilot labels. **Clip 072's FAIL is disputed by an assistant spot audit**, so the [manual-review queue](../outputs/analysis/video-acceptance-20260910-final/manual-review-queue.json) contains 17 clips: the 16 REVIEWs plus 072. Raw judgments and verdict counts are preserved.

The cohort contains 70 original outputs and two locally corrected derivatives. It was already selected and deduplicated by the gallery; these counts are not an unfiltered generation success rate.

| Family | Videos | PASS | FAIL | REVIEW |
|---|---:|---:|---:|---:|
| G-12 | 21 | 0 | 20 | 1 |
| G-21 | 1 | 0 | 0 | 1 |
| O-15 | 12 | 0 | 11 | 1 |
| O-17 | 19 | 1 | 11 | 7 |
| O-18 | 7 | 0 | 3 | 4 |
| O-39 | 12 | 0 | 10 | 2 |

Of the 72 clips, **27 meet all four quality floors**. The judge or numeric checks flag task violations in 52 clips, while 23 have a severe quality defect; 20 have both. These overlapping counts explain why acceptable appearance alone rarely produces acceptance.

## Acceptance rule

Every mandatory semantic and applicable numeric gate must pass, and clarity, natural appearance, temporal consistency, and motion must each score at least 4/5. A mandatory failure or a quality score of 1–2 yields FAIL; unresolved evidence or a score of 3 yields REVIEW. Timing and rendered trajectories may vary while the task logic and final answer remain intact. These thresholds are proposed operating rules, not literature-certified cutoffs.

Image inventories are extracted without the reference answer or intended counts. A separate candidate-only video observation supplies quality scores, followed by a reference comparison. Generation prompts and previous gallery verdicts are excluded from the judge inputs. Local color, angle, and supported position measurements can veto a confident semantic judge.

## Passed candidate and review priorities

The provisional PASS is **052, “Whole Scene” (O-17)**: two warm-colored projected circles merge into one teal circle at the reference midpoint. All four quality dimensions score 4/5. Its three terminal ΔE00 measurements are approximately **0.55, 0.54, and 0.97**, against the pilot tolerance of 5. The supplementary spot audit found no clear contradiction in the inspected initial, transition, and terminal images.

[Candidate 052 video](../outputs/omni-week-gallery/videos/052-O-17-9df6760e.mp4) · [Full judgment](../outputs/analysis/video-acceptance-20260910-final/items/052/result.json) · [Spot audit and measured positions](../outputs/analysis/video-acceptance-20260910-final/items/052/spot-audit.json)

**Appearance-only review cases:** [042](../outputs/analysis/video-acceptance-20260910-final/items/042/result.json), [044](../outputs/analysis/video-acceptance-20260910-final/items/044/result.json), [045](../outputs/analysis/video-acceptance-20260910-final/items/045/result.json), [046](../outputs/analysis/video-acceptance-20260910-final/items/046/result.json), [048](../outputs/analysis/video-acceptance-20260910-final/items/048/result.json). These satisfy the semantic/numeric checks and the other quality floors, but appearance is rated 3/5. Their rendered circles look like digital overlays on textured backgrounds. Allowing appearance=3 would add 5 passes; that is a sensitivity analysis, not a change to the frozen rule.

**Path-certificate-only review cases:** [021](../outputs/analysis/video-acceptance-20260910-final/items/021/result.json), [070](../outputs/analysis/video-acceptance-20260910-final/items/070/result.json). The video judge and other checks pass, but no calibrated cell tracker and logical route certificate is available. G-12/O-39 cannot obtain an automatic path PASS from a VLM assertion alone.

O-17 clips 043 and 047 also have color measurements near the provisional boundary. Several optics clips need a calibrated view or more reliable ray localization. REVIEW therefore includes both potentially usable videos and cases the verifier cannot resolve.

## Findings and audit discrepancies

- **008:** two robots and seven papers appear initially; the final robot is above the goal. An initial judge had falsely passed this clip. The independent image inventory now catches the extra objects and off-goal endpoint.
- **035:** the image quality scores are all 4, but the merged result stays orange. The numeric color gate rejects it even though the semantic comparison passes.
- **051:** a teal result exists, but another red spot remains. The inventory rejects the extra entity; finding the target color somewhere is insufficient.
- **054:** the measured refracted angle is about 8.05–8.16°, versus the 3.93° reference. The numeric gate rejects it. Narrowing the red-ray mask to exclude warm wood tones made that measurement possible without changing the angle tolerance.
- **068:** the locally corrected derivative reaches its endpoint through a reported jump at about 6.438s. Matching the endpoint alone does not demonstrate a continuous route.

- **072:** the video observer says all trail dots persist, but the first six dots visible at 1.5s are absent in the terminal image. The comparison separately rejects an allegedly missing wall and a path crossing it; the inspected first frames show the relevant hedge segment is present, so that rejection explanation is disputed. [Saved audit and evidence](../outputs/analysis/video-acceptance-20260910-final/items/072/spot-audit.json). Route/mark review remains necessary. The automated FAIL is retained as a model output and additionally routed to manual review.

## Validation and limits

**32 repository tests pass**, including wrong-answer vetoes, independent extra-object counts, ambiguous observations, late color changes, warm-background ray extraction, bounded retries, and preservation of local measurements when the API fails. A technical-only run and replay from its saved implementation also completed.

**Five of five numeric control expectations passed:** original O-15 endpoint, original O-17 color, 25% slower valid O-17 color, deliberately wrong O-17 color, and original O-18 angle. [Control measurements](../outputs/analysis/video-acceptance-20260910-final/control-validation.json). The earlier semantic controls verified the valid and slowed reference sequences; the later repeated control API run was interrupted, so its numeric checks were evaluated independently from the saved observations. Abstract controls intentionally fall below the natural-appearance floor.

These controls and assistant spot audits do **not** measure independent human acceptance precision or recall. The results remain provisional, with `release_certified: false`. Grid/path tracking, projection calibration, and natural-appearance calibration are the principal remaining limitations. VBench/DOVER pretrained models were not run.

The first two batch attempts encountered network and provider failures. The final recovery retained successful observations and attempt histories, explicitly increased the lifetime attempt cap to six, and used an idle-sleep inhibitor. The final unresolved-error IDs are: none. All primary results use the same Gemini 3.1 Pro judge; a separate, unsuccessful alternate-model probe for 072 was not used in these scores.

## Artifacts and reproduction

- [Per-video report](../outputs/analysis/video-acceptance-20260910-final/report.md) and [CSV](../outputs/analysis/video-acceptance-20260910-final/results.csv).
- [Provisional pass manifest](../outputs/analysis/video-acceptance-20260910-final/provisional-pass-manifest.json), [review manifest](../outputs/analysis/video-acceptance-20260910-final/review-manifest.json), and [fail manifest](../outputs/analysis/video-acceptance-20260910-final/fail-manifest.json).
- [Frozen run settings](../outputs/analysis/video-acceptance-20260910-final/run.json), [contracts](../outputs/analysis/video-acceptance-20260910-final/contracts.json), and [environment](../outputs/analysis/video-acceptance-20260910-final/environment.json).
- [Implementation and commands](video-acceptance-implementation.md).
- [Literature-grounded acceptance proposal](generated-video-acceptance-criteria.md).

```bash
PYTHONPATH=outputs/analysis/video-acceptance-20260910-final/implementation .venv/bin/python -m think_gen.verification \
  --manifest outputs/omni-week-gallery/manifest.json \
  --output outputs/analysis/video-acceptance-20260910-final \
  --judge gemini --workers 8 --api-attempts 6
```
