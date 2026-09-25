# Fidelity-first best-of-five review

Protocol: `fidelity-specialist-v2`, implemented in
`scripts/natural_omni/selection_review.py`. This protocol selects the best available
candidate from five seeds while keeping acceptance separate. It does not certify
benchmark correctness. The previous 200-video run demonstrated why this matters:
manual review found wrong starting tiles and inserted objects even when final
answers or automated ratings looked acceptable.

## Independent evidence and four stages

1. **Source contract, once per original sample.** A fresh Google Pro context sees
   the full abstract ground-truth video, actual first and last frames, dense
   timestamped sheets, original task text and optional source measurements. It does
   not receive the generative source plan or any natural candidate. It records
   timed critical constraints for opening, intermediate actions and ending,
   including source uncertainty. Source observations are not silently treated as
   measured ground truth: the later judges must report contradictions.
2. **Unanchored candidate inventory, once per seed.** A separate context receives
   only that candidate's complete video, actual endpoints and dense sheets. It sees
   no source, natural reference, expected counts, generation prompt or previous
   ratings. It enumerates visible task objects separately at the opening and ending,
   with identities, normalized centers, markings and explicit uncertainty. Source
   contracts independently enumerate their own endpoints. Occluded or ambiguous
   counts cannot be guessed into acceptance.
3. **Per-candidate fidelity review, once per seed.** A separate context sees the
   full source, common natural reference, full candidate and actual endpoints plus
   dense sheets. The source contract is supplied as independently derived evidence.
   Every constraint receives a timed pass, fail or uncertain finding. Scores for
   starting state, count/identity, geometry, motion/timing, interactions, ending,
   camera, reference consistency and realism remain separate. These reviews can
   start while other videos are still generating.
4. **Blind comparison, once all five are ready.** A fresh context sees the source
   and all five full videos (six video inputs total), natural reference, endpoints
   and dense sheets. It does not receive generation seeds, model names or first-pass
   scores. It ranks all five and searches for additional critical errors or source
   contract mistakes. Findings from either review pass can disqualify a candidate;
   a comparative preference cannot erase a first-pass critical failure.

The planned 500 samples require 500 source reviews, 2,500 independent inventories,
2,500 candidate reviews and 500 comparisons: 6,000 Google review requests before retries.
These are separate from generation-source planning and image review requests.
All model inference uses the configured Google API. CPU extraction/decoding can run
in Kubernetes workers with a shared run root; review inference itself needs no GPU.

## Temporal evidence

Google documents static video processing at 1 FPS by default and warns that fast
events can be missed. The Interactions API supports a custom `processing.fps`
setting. This protocol requests `min(8, native FPS)` for every full input video and
also extracts chronological sheets at that rate, always including the real final
frame. It performs a separate full-file decode check.
[Google video-understanding documentation](https://ai.google.dev/gemini-api/docs/video-understanding).

Dense sheets supplement full videos; they are not substitutes. The local decoder
checks every frame for readability, but the semantic reviewer is not guaranteed to
understand every frame, contact or fast event. Unresolved critical evidence fails
acceptance. The maximum six videos in one comparison fits Google's documented
ten-video limit. Requests above a conservative 19 MB serialized inline guard first
compress PNG images to JPEG without changing dimensions. If still large, video
proxies reduce spatial width to 640 pixels while preserving every frame, FPS and
the full clock; endpoint images remain at full dimensions. Each adaptation keeps
original/sent hashes, streams and a full-decode check. The prompt explicitly reports
compression/resolution limits. No time trimming or frame dropping is permitted.
This guard is local policy, not the provider's absolute limit.

For G-158 only, a narrow red-annulus counter checks full-resolution actual endpoints.
It requires stable results across three color thresholds, unmarked openings and a
unique geometric match for every source final ring. Only additional task-sized
rings within the source marker region produce a critical contradiction. Other
families, changed marker colors, initial red-ring background clutter, missing or
ambiguous correspondence and unstable detections produce explicit abstention.
This measurement does not certify general object counts or motion.

## Acceptance and selection rules

`automated_acceptance=true` requires all of the following:

- All critical source constraints pass with source confidence at least 0.8 and no
  stated source uncertainty; the source contract is sufficient.
- Neither review reports an unresolved critical fact or a critical/major error;
  no checked constraint fails and the comparison does not dispute the source.
- Every score is at least 3/4, including realism and natural-reference consistency.
- The candidate fully decodes, and duration agrees within
  `max(0.1 seconds, two candidate frames)`. Material shortening is a critical
  failure; extension is a major failure. This duration check does not prove motion.

Ranking first prioritizes acceptance, then known critical errors, critical
uncertainties and other substantial errors, then the blinded comparison preference.
Stable hashes/seed values are only final local tie breakers. `best_available`
always identifies one of the five reviewed clips, even if every candidate fails.
`accepted_best` is null when the best available clip fails acceptance.
`quality_certified` is always false: automated visual evidence still needs
calibration and independent human review before benchmark release.

## Execution and artifacts

Run these only after the run's scene catalog and generation protocol are frozen:

```bash
python -m scripts.natural_omni.selection_review worker \
  --root outputs/natural-omni-500x5-v1 --family G-13 --sample 00000 \
  --stage source-contract
python -m scripts.natural_omni.selection_review worker \
  --root outputs/natural-omni-500x5-v1 --family G-13 --sample 00000 \
  --stage inventory --seed 202
python -m scripts.natural_omni.selection_review worker \
  --root outputs/natural-omni-500x5-v1 --family G-13 --sample 00000 \
  --stage candidate --seed 202
python -m scripts.natural_omni.selection_review worker \
  --root outputs/natural-omni-500x5-v1 --family G-13 --sample 00000 \
  --stage comparison
```

The controller must put bounded execution around each worker. Unknown prior
provider requests are not automatically repeated; a reviewed retry uses an explicit
new `--attempt`. Completed identical work resumes without another POST.

Inputs use `manifest.json` with `seeds=[101,202,303,404,505]`, source-specific
`inputs/FAMILY/SAMPLE/padded.mp4`, existing `selections/FAMILY/SAMPLE.json` reference
selection, and `videos/FAMILY/SAMPLE/seed-SEED/attempt-NN/raw.mp4`. All five seeds use
the same selected reference; the review pipeline does not modify generation inputs.

Outputs:

- `specialist-reviews/FAMILY/SAMPLE/blind-mapping.json`: reproducible pseudorandom
  anonymous IDs, invariant to seed list order and request completion order.
- `specialist-reviews/FAMILY/SAMPLE/{source,inventory-seed-SEED,seed-SEED,comparison}/attempt-NN/`:
  exact prompt, sanitized Google request, response, original structured output,
  pinned evidence, normalized review and (when applicable) code-enforced decision.
- `validation-error.json` distinguishes invalid provider JSON from a local repair:
  incomplete inventories or missing required checks require an explicit new review
  attempt. Missing comparison publication can be rebuilt locally from its complete
  pinned review using `publish_selection(...)`, without another model call.
- `best-of-five/FAMILY/SAMPLE.json`: ranked five, selected exact video path/hash,
  acceptance state and comparison provenance.
- Per-source and per-candidate `specialist-evidence/`: full-decode verification,
  true first/last frames, dense time-labelled sheets and their checksums.

Use `latest_review(...)` for current evidence and `current_selection(...)` for
publication. They reject stale decisions after any source, reference, video or
relevant review version changes. Do not infer readiness only from the existence of
an old `best-of-five` JSON file. The generation plan is explicitly recorded as
unused by the fidelity evaluator.

## Derived final-answer annotation geometry

`annotation_geometry.py` adds an offline, explicitly scoped veto for G-131/G-134
sources with SHA-pinned `native-static-annotation-v3` static expanding red-ring
measurements. It compares the actual first and last decoded frames, using the
authoritative active source region without registering away position errors.
Three independently thresholded red masks must identify a closed, near-circular
annulus and agree on an extent, thickness or center contradiction. Extent tolerance
is 15%; radial-band tolerance is 75%, with a three-pixel minimum error at an active
720-pixel width; center tolerance is 1.5% of the active region. These conservative
thresholds are a narrow regression safeguard, not validated general family metrics.
Missing source evidence, unsupported families, broken/filled or ambiguous rings,
stray red components and unstable soft-glow boundaries explicitly abstain. A
within-tolerance measurement does not establish counts, timing or semantic accuracy.

Original provider prompts, `raw.txt`, `evidence.json`, and `review.json` remain
unchanged. Each candidate review gets `annotation-geometry.json` and
`assessment-with-annotation-geometry.json`. These pin the exact native source,
candidate, provider review, source supplement, source measurement and measurement
policy/implementation hashes. `effective_candidate_decision(...)` returns the
original decision criteria plus measured major-error vetoes, or `None` if no
current review exists. A geometry measurement cannot remove a provider failure.

Selection publication applies those effective decisions and pins every derived
assessment. A stale or missing derived policy makes `current_selection(...)`
return `None`; `publish_selection(...)` then repairs publication locally from the
unchanged complete comparison response. It does not repeat Google source-contract,
inventory or comparison requests solely because this measurement policy changed.

Offline calibration artifacts in
`outputs/natural-omni-500x5-annotation-geometry-calibration-v1/` retain the exact
three independently inspected current G-131/00003 videos and original reviews.
Seed 303 changes from accepted to rejected for oversized/thick final ring; seed
404 remains accepted; seed 505 remains rejected for unwanted literal text despite
having a ring within tolerance. No Google request or generation-input edit was
needed for this calibration.

## Exact-media manual vetoes

`manual_veto.py` supports only rejection records at
`manual-review-vetoes/FAMILY/SAMPLE/seed-SEED/VIDEO_SHA256.json`. Each record pins
the native source, natural reference and candidate hashes, the reviewer and
observation time, concrete major/critical issues with time intervals, and an
`evidence` list of campaign-relative paths plus SHA-256 checksums. A changed source
or reference makes a record explicitly `not_applicable`; missing records are
`absent`. Applicable proof corruption is an error, never a positive decision.
Only a fully validated rejection becomes `applied`. No manual acceptance or
certification disposition is supported.

The existing derived candidate sidecar pins the optional veto file, supporting
proofs and veto implementation. `technical.manual_veto` explains its scope and
disposition; its issues supplement all original visual and measured checks.
Provider `review.json`, raw responses and generation inputs remain untouched.
Changing an applicable record or its proofs invalidates the local derived decision
and best-of-five publication. A Google re-review of unchanged media cannot erase
the manual defect: the veto is keyed to exact media rather than a particular
provider review attempt. Gallery and controller caches must watch these sparse
records and proofs without invalidating generation or independent source evidence.

The first authored record rejects G-131/00000 seed 303's incorrect opening layout
and relative object sizes, which the candidate specialist falsely accepted despite
an independent inventory recording the displaced centers. Its prior manual
observations, source/reference/candidate first frames and blue-component measures
are preserved under `preflight/manual-production-audit-r2/`. The new isolated
`outputs/natural-omni-500x5-manual-veto-calibration-v1/` checks this false positive
alongside the three original annotation-geometry controls, without Google calls.

## Verification

The offline behavioral tests cover a complete mocked source-to-five-comparison
cycle, source/video tampering, stale selections, seed blinding, correct endings
with wrong or unknown intermediate motion, all-five-failed selection, comparative
preference failing to override critical vetoes, timestamp/coverage validation and
actual-last-frame dense extraction. They make no paid model calls.

```bash
python -m pytest tests/natural_omni/test_selection_review.py -q
```
