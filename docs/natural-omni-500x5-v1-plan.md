# All 500 VBVR sources, five seeds each

This campaign produces 2,500 full-length natural-domain videos from the 500
original benchmark IDs, then selects one best available candidate per source.
The user authorized Google API generation and Kubernetes compute. Work lives on
branch `natural-omni-v2v-codex`, in the separate worktree of the same name.

## Frozen inputs and natural settings

- Dataset: `Video-Reason/VBVR-Bench-Data`, revision
  `006728f928df27191e98c285d3e825298fb1d7cf`.
- All 50 in-domain and 50 out-of-domain families, original IDs `00000` through
  `00004` in every family. Byte-identical sources remain separate benchmark IDs.
- Seeds: `101`, `202`, `303`, `404`, `505`.
- Run directory: `outputs/natural-omni-500x5-v1`.
- Family settings: [readable catalog](natural-omni-500x5-domain-catalog-v1.md)
  and [machine-readable catalog](natural-omni-500x5-domain-catalog-v1.json).
- Catalog SHA256:
  `5024f2e81b900aa727de1ea1ad32eb7c8372fb65afc9f0d51ccfa348dd61295a`.

The catalog records 100 selected settings, 200 unused alternatives and the
previously attempted settings. Each selected family has explicit object
counterparts, at least three background details, source invariants and failure
risks. The source's actual geometry, counts and events take precedence over a
generic family description. Inherently symbolic or nonphysical tasks use a
clearly described physical display or optical demonstration where necessary.
Background detail uses existing scene space; it must not shrink or obscure the
task. External black padding remains fixed.

The catalog was reviewed and approved internally before generation. Its frozen
copy and hash are required by the controller. Domain-use events distinguish
attempts, provider failures, completed references and completed videos. Future
campaigns should consult both the registry and these actual use events before
choosing another setting; reserved alternatives are not evidence of generation.

## Generation

1. Check every downloaded file against its pinned checksum. Pad videos spatially
   to the API canvas while retaining the source frame count, FPS and duration.
   Decode the complete video and save its real first and last frames.
2. `gemini-3.1-pro-preview` examines the complete source at up to 8 FPS, actual
   endpoints and a labelled contact sheet. It writes a source-specific opening,
   event sequence, ending, object mapping and direct image/video instructions
   within the frozen family setting.
3. `gemini-3.1-flash-image` edits the source opening into that setting. A reference
   review checks layout, counts, dimensions, task information and naturalness.
   Up to three produced references can use logged corrections; known failed API
   requests have a separate bounded transport retry allowance. If none passes,
   the best available reference remains explicitly diagnostic in the record.
4. Freeze one selected reference, one source and one video prompt per source ID.
   `gemini-omni-1.1-flash` receives `VIDEO_0` as the abstract source and
   `IMAGE_REF_0` as the natural appearance reference, using video task `edit`.
   Generate the five seeds from the same frozen inputs and prompt.
5. For sources longer than the API's ten-second editing limit, use consecutive
   native-frame segments. Each segment receives the corresponding abstract
   motion. The first uses the selected natural reference; later segments use
   the previous generated segment's actual final frame. Keep the seed fixed,
   join every generated segment and check decoded-frame conservation. Record
   boundaries for continuity review. Never deliver only a shortened segment.

The Google API accepts an appearance reference and source video; this is not a
hard first-frame or pixel-exact trajectory constraint. Seeds expose alternative
outputs but do not establish deterministic reproducibility. Exact prompts,
request parameters, input/output hashes and provider results remain on disk.

The first batch exposed incorrect approximate transition times and a shifted
reference that its model review missed. Resume revision 2 adds SHA-pinned native
frame measurements for 46 applicable sources and a measured reference geometry
veto for G-131/G-134. Unsupported measurements abstain. Corrections retain raw
provider responses; an explicit input revision preserves the one old video as
superseded history before generating five current candidates from revised inputs.
See [timing audit](natural-omni-500x5-source-timing-audit.md) and
[input revision history](natural-omni-500x5-input-revisions.md).

Resume revision 3 adds evidence-based recovery from intermittent API failures,
longer local worker deadlines, and a narrow measured answer-ring veto after a
manual check found an oversized ring that the provider review had accepted.
Original provider reviews and frozen five-seed generation inputs stay intact.
See [runtime revision r3](natural-omni-500x5-runtime-r3.md) for limits, retained
unknown outcomes and the separately reviewed single-image replacement.

## Independent review and selection

The specialist reviewer first constructs its own source contract from the
abstract evidence, independently of the generation plan. Each candidate then
gets a separate opening/ending inventory in a fresh model context that does not
see the expected source counts. This was added after calibration exposed a
source-aware reviewer confidently describing four objects when the actual
candidate ending contained five.

The candidate review compares the source contract, independent inventory,
complete videos, dense frame evidence and actual endpoints. It checks identity
and count, geometry, motion and timing, physical contacts, ending, camera,
reference consistency and realism. Narrow image measurements can supply
additional evidence only when their applicability and confidence are verified;
an unsupported measurement must abstain.

After all five candidate reviews, a comparison sees source plus all five
videos under blinded labels. It chooses `best_available` separately from
`accepted_best`. Critical errors or critical uncertainty veto acceptance, and
all five candidates may be rejected. Each review and selection is tied to the
exact source, reference, candidate and review versions. Automated acceptance is
an advisory assessment, not certification of a correct benchmark. The known-bad
calibrations and any missed flaws are retained alongside the reviewer notes.

See [specialist review details](natural-omni-500x5-specialist-review.md).

## Durable execution and delivery

A CPU Kubernetes controller in context `nautilus`, namespace
`svcl-self-improve`, operates from the run's isolated directory on
`think-gen-outputs-pvc`. Preparation uses a separate job without API credentials.
The controller uses bounded concurrency, a filesystem lock, durable attempt
records and a run-specific Google Secret. No GPU inference is required.

Successful requests resume from their saved artifacts. Known transient HTTP
failures get explicit, delayed, bounded retries. An interrupted POST with no
provider interaction ID is preserved for reconciliation instead of silently
reposted. Completed comparison publication can be repaired locally without
another provider request. Rate-limit responses pause scheduling and reduce
video concurrency. Kubernetes restarts alone do not authorize another API call.

The report contains a 100-family index and separate family pages with source,
natural reference, five seed videos, actual opening-frame posters, exact prompts,
reviews and the selected candidate. Missing local media are labelled until the
cluster mirror catches up. Final coverage must show 2,500 completed candidates,
2,500 inventories, 2,500 candidate reviews and 500 current selections. Accepted
and rejected totals are reported separately. The selected 500 videos and all
candidate/provenance artifacts are retained for review and future experiments.

## Cost and capability evidence

The configured key's available-model catalog was checked before launch. Official
Google documentation was reviewed on 2026-09-14, and the reviewer video processing
configuration was tested with live API calls on existing generated videos.

- [Omni editing inputs and limits](https://ai.google.dev/gemini-api/docs/omni).
- [Video understanding and frame sampling](https://ai.google.dev/gemini-api/docs/video-understanding).
- [Current pricing](https://ai.google.dev/gemini-api/docs/pricing).
- [Project rate limits](https://ai.google.dev/gemini-api/docs/rate-limits).

Preparation records an output-only video estimate using total source seconds
times five and the documented 720p rate. It excludes input tokens, images,
reviews, thinking and failed/retried requests. The manifest's original 9,000-unit
reservation ceiling is preserved. Revision 3 uses a run-local 15,000-unit
allowance for the same finite output targets and retained retry attempts. These
flat accounting reservations are not actual Google charges, a provider-enforced
spend cap or a prediction of the invoice. Actual model usage and attempt records
must be reported separately from these planning assumptions.
